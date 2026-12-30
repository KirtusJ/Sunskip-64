import struct
table = struct.unpack_from('<1024h',open('Heliograph/assets/heliograph.pack','rb').read(),4)
def sample(n,y,p):
    sn,cn,sp,cp=(table[k%1024] for k in [y,y+256,p,p+256])
    x,h,z=n
    rx=(cn*x+sn*z)>>14
    rz=(cn*z-sn*x)>>14
    ry=(cp*h-sp*rz)>>14
    return (rx+127)//2,(ry+127)//2
for yaw in (0,128,256,512):
    hits={sample((i*2-126,0,0),yaw,-85)[0] for i in range(84)}
    print('legacy',yaw,'horizontal bins',len(hits))
for pitch in range(-128,1):
    ref={sample((0,i*3-126,0),0,pitch) for i in range(84)}
    assert len(ref)==84,(pitch,len(ref))
    for yaw in range(1,1024):
        assert all(sample((0,i*3-126,0),yaw,pitch)==sample((0,i*3-126,0),0,pitch) for i in range(84))
print('PASS 84 vertical swatches, all 1024 yaws and 129 pitches')

