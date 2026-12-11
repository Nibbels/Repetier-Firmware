"""Join actual StartLine, shared ADC delivery and existing numerical setter.

Reuse both private replays. Only the session handoff is new. The supplied
stage/rate/aperture schedule and clock are not physical motion evidence.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def compose(source, replace):
    source = replace(source, '#include <vector>\n', '#include <vector>\nstatic unsigned oracleVisits=0,oracleStarts=0,oraclePublications=0,oracleRetries=0;\n')
    source = replace(source, 'static StrainGauge gauge;', 'namespace Printer {StrainGauge strainGauge;}\nstatic auto& gauge=Printer::strainGauge;')
    source = replace(source, 'static uint32_t now = UINT32_MAX-900;', 'static uint32_t& now=clockMs;')
    source = replace(source, 'Unsupported,NoHeadroom}', 'Unsupported,NoHeadroom,EarlyStage,EarlyFault,LateRetry,LateSkip,WrongAperture}')
    source = replace(source, 'Profile::Unsupported,Profile::NoHeadroom}', 'Profile::Unsupported,Profile::NoHeadroom,Profile::EarlyStage,Profile::EarlyFault,Profile::LateRetry,Profile::LateSkip,Profile::WrongAperture}')
    first = source.index('static void tick(int16_t digits){')
    last = source.index('static void beginRecognition(', first)
    source = source[:first] + '#include "task0043-prime-owned-delivery.inc"\n' + source[last:]
    source = replace(source, '    reference.reset();\n}', '    reference.reset();latestOwned=false;referenceBegins=deniedBaselines=0;\n    if(recognition)SessionDelivery::begin();\n}')
    source = replace(source, '    if(profile==Profile::MissingHigh&&label==2)label=0;', '''    if(profile==Profile::EarlyStage)label=services<=300?(services-1)/100+1:0;
    if(profile==Profile::EarlyFault&&services==20)failAndRecover();
    if(profile==Profile::MissingHigh&&label==2)label=0;''')
    source = replace(source, 'if(reference.begin(gauge,now,1,acquisition))reference.startPlateau(now,750);', 'if(beginOwnedReference())reference.startPlateau(now,750);')
    # All numerical consumption moves to the common delivery entry, not
    # the particular producer/wait caller of Commands::serviceStrainGauge.
    first = source.index("        // A sealed numerical reference remains conditional")
    last = source.index("        reference.poll(gauge,now,1,label!=0,true);", first)
    last = source.index("\n", last) + 1
    source = source[:first] + source[last:]
    source = replace(source, 'prepared=proposePresetAtRate(reference,rate,Allowance::AddDigits,500,cap,p);', 'prepared=latestOwned&&sessionValid()&&proposePresetAtRate(reference,rate,Allowance::AddDigits,500,cap,p);')
    source = replace(source, '    if(profile==Profile::LateContext)reference.invalidate();', '''    if(profile==Profile::LateRetry){assert(prepared);failAndRecover();}
    if(profile==Profile::LateSkip){assert(prepared);assert(Printer::startLine.requestSkip());}
    if(profile==Profile::LateContext)reference.invalidate();''')
    source = replace(source, 'if(recognition&&producerOK&&prepared&&reference.state()==State::Ready', 'if(recognition&&producerOK&&prepared&&latestOwned&&sessionValid()&&reference.state()==State::Ready')
    source = replace(source, '    prepared=false;reference.reset();recognition=false;producerOK=false;', '    if(recognition)SessionDelivery::end();\n    prepared=false;latestOwned=false;reference.reset();recognition=false;producerOK=false;')
    # Each run resets PrintJob as an independent test case. A preceding
    # terminal case has settled the gauge to Off; restart acquisition
    # only in this simulated new boot, not during the old terminal job.
    source = replace(source, '    adc.disconnected=false;gauge.clearZeroOffset();',
                     '    adc.disconnected=false;gauge.clearZeroOffset();gauge.begin(now);')
    source = replace(source, '    const auto starts=adc.triggers.size();\n    GCode c(enabled);', '''    nextTrigger(); // old conversion begins at exactly the entry clock tick
    const auto starts=adc.triggers.size();
    const auto old=SessionDelivery::old,equal=SessionDelivery::equalTimeOld,owned=SessionDelivery::accepted;
    const auto revoked=SessionDelivery::revoked,delivered=deliveries;
    GCode c(enabled);''')
    source = replace(source, '    assert(reference.state()==State::Idle);', '''    assert(reference.state()==State::Idle&&!active&&!latestOwned&&SessionDelivery::phase==SessionDelivery::Phase::Idle);
    if(!enabled)assert(deliveries==delivered&&SessionDelivery::accepted==owned&&SessionDelivery::old==old);
    if(expected)assert(SessionDelivery::old==old+1&&SessionDelivery::equalTimeOld==equal+1&&referenceBegins==1);
    if(enabled&&(p==Profile::EarlyStage||p==Profile::EarlyFault))assert(!referenceBegins&&deniedBaselines==1);
    if(enabled&&(p==Profile::EarlyFault||p==Profile::LateRetry))assert(SessionDelivery::revoked>=revoked+2);
    // Normal ADC service after retirement cannot publish to the old collector.
    adc.disconnected=false;const auto d=deliveries;
    if(printJob.emergencyLocked())verifyTerminalRetirement([]{tick(600);});
    else nextPublication();
    assert(deliveries==d);
    assert(senseOffsetControl.limitsMatch(active));''')
    # The local variable named active is the pre-existing limits snapshot.
    source = replace(source, 'State::Idle&&!active&&!latestOwned', 'State::Idle&&!::active&&!latestOwned')
    source = replace(source, 'for(bool enabled:{false,true})', 'for(bool enabled:{true,false})')
    source = replace(source, 'assert(cases==64&&accepted==6);', 'assert(cases==74&&accepted==6&&SessionDelivery::sequenceWrapSeen&&SessionDelivery::timeWrapSeen);')
    source = replace(source, 'Task0043 collector-to-exit: tools=%d cases=%u accepted=%u; actual gauge, supported reference, producer failure and manual selection PASS', 'Task0043 session-owned collector-to-exit: tools=%d cases=%u accepted=%u; old=%u equal-time=%u revoked=%u PASS')
    source = replace(source, 'NUM_EXTRUDER,cases,accepted);', 'NUM_EXTRUDER,cases,accepted,SessionDelivery::old,SessionDelivery::equalTimeOld,SessionDelivery::revoked);')
    source = replace(source, '    std::printf("Task0043 session-owned collector-to-exit:', '    assert(terminalRetirements==1);\n    std::printf("Task0043 prime collector terminal retirement: tools=%d cases=%u PASS\\n",NUM_EXTRUDER,terminalRetirements);\n    std::printf("Task0043 session-owned collector-to-exit:')
    return source


def session_core(tests, replace, sequence_base):
    """Reuse the independently checked event admission, not a second latch."""
    session = (tests / "task0043-adc-session.inc").read_text(encoding="utf-8")
    session = session[:session.index('static void pump(){')]
    # Expose the result of the previously tested admission predicate. Do
    # not use the independent serial oracle as a numerical admission input.
    session = replace(session, 'void observe(uint32_t now,uint8_t events){', 'bool observe(uint32_t now,uint8_t events){\n    bool owned=false;')
    session = replace(session, '        if(admitted){', '        if(admitted){\n            owned=true;')
    session = replace(session, "uint32_t(UINT16_MAX)-1+oraclePublications", sequence_base + "+oraclePublications")
    return session.rstrip()[:-1] + '    return owned;\n}\n} // namespace SessionDelivery\n'


def fragments(tests, fw):
    shared = runpy.run_path(str(tests / "task0043-prime-collector-exit.py"))
    producer = runpy.run_path(str(tests / "task0043-prime-producer-exit.py"))
    adc = runpy.run_path(str(tests / "task0043-adc-events.py"))
    replace = producer["replace"]
    files = shared["fragments"](tests, fw)
    files["collector.cpp"] = replace(files["collector.cpp"], 'struct HAL {static uint32_t timeInMilliseconds(){return services;}};', 'static uint32_t clockMs=UINT32_MAX-900;\nnamespace HAL {uint32_t timeInMilliseconds(){return clockMs;}}')
    files["collector.cpp"] = replace(files["collector.cpp"], 'namespace Commands {', 'namespace Commands {\nvoid serviceStrainGauge();')
    files["collector.cpp"] = replace(files["collector.cpp"], '#include "task0043-prime-collector-exit.inc"', '#include "owned-collector.inc"')
    header, driver = ((fw / "StrainGauge.h").read_text(encoding="utf-8"), files["strain-gauge-firmware.inc"])
    files["StrainGauge.h"] = replace(header, '    uint16_t sequence_ = 0;', '    uint16_t sequence_ = UINT16_MAX - 15;')
    anchor = 'uint8_t StrainGauge::service(uint32_t now, TriggerMode trigger) {'
    files["strain-gauge-firmware.inc"] = replace(adc["instrument"](driver), anchor, anchor + '\n    ++oracleVisits;')
    commands = (fw / "Commands.cpp").read_text(encoding="utf-8")
    first = commands.index('void Commands::serviceStrainGauge()')
    delivery = commands[first:commands.index('\nstatic void serviceThermalEmergency() {', first)]
    files["delivery.inc"] = replace(delivery,
        '    finishSenseOffsetService(before, now, events);',
        '    finishSenseOffsetService(before, now, events);\n'
        '    if (Printer::startLine.active() && recognition) deliver(now, events);')
    files["delivery.inc"] = (tests / "task0043-delivery-boundary.h").read_text() + "\n" + files["delivery.inc"]
    files["session-core.inc"] = session_core(tests, replace, "uint32_t(UINT16_MAX)-15")
    files["owned-collector.inc"] = compose((tests / "task0043-prime-collector-exit.inc").read_text(encoding="utf-8"), replace)
    return files


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    files = fragments(tests, fw)
    with TemporaryDirectory(prefix="rfx-task0043-owned-collector-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content, encoding="utf-8")
        for tools in (1, 2):
            exe = build / f"owned-{tools}"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), "-I", str(tests), f"-DNUM_EXTRUDER={tools}", str(build / "collector.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
