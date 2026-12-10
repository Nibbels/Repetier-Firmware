// Independent, explicit wire representation and MSB-first CRC bit oracle.
static uint8_t rev8(uint8_t x){uint8_t y=0;for(int i=0;i<8;i++){y=uint8_t(2*y+(x&1));x>>=1;}return y;}
static uint32_t crc(const std::vector<uint8_t>& b){uint32_t x=UINT32_MAX;for(uint8_t v:b){x^=uint32_t(rev8(v))<<24;for(int i=0;i<8;i++)x=(x<<1)^((x&0x80000000u)?0x04c11db7u:0);}uint32_t y=0;for(int i=0;i<32;i++){y=(y<<1)|(x&1);x>>=1;}return y^UINT32_MAX;}
static void add(std::vector<uint8_t>& b,uint32_t v,unsigned n){while(n--){b.push_back(v&255);v>>=8;}}
static uint32_t get(const uint8_t* p){return uint32_t(p[0])+uint32_t(p[1])*256u+uint32_t(p[2])*65536u+uint32_t(p[3])*16777216u;}
static void checkRecord(const uint8_t* p,uint32_t seq,const uint8_t* payload,uint32_t count){
    const uint8_t slot=uint8_t(seq-1);
    assert(get(p)==0x966958a7u && p[4]==0xd6 && p[5]==3 && get(p+6)==seq);
    assert(std::equal(payload,payload+26,p+10));
    std::vector<uint8_t> b{slot,0,0xd6,3};add(b,seq,4);b.insert(b.end(),payload,payload+26);
    uint32_t base=crc(b);assert(get(p+36)==base);
    uint32_t have=1;
    for(unsigned cell=0;cell<2;cell++){const uint8_t* q=p+40+cell*8;uint32_t c=get(q);b={0xc6};add(b,seq,4);add(b,base,4);b.push_back(slot);b.push_back(uint8_t(cell));add(b,c,4);if(c>=2&&get(q+4)==crc(b))have=std::max(have,c);}
    assert(have==count);
}
