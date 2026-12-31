/* A process owns one Sunskip session. No draw API or asset pack at runtime. */
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#define SPACE (1024*1024)
#define SKY_SIM_HEADER "../server/sim-game.h"
#include "../engine/runtime.h"
#include "sine.h"
#include "snapshot.h"

static uint32_t sequence;
void sim_init(void){
    used=side=collections=fault=sequence=0;
    h_literals();
    root=h_list(34);
    for(int i=0;i<34;i++)h_set(root,i,0);
    h_set(root,SK_M,mo_new());
    h_set(root,SK_CAM,h_list(11));
    H scene=h_list(7),dust=h_list(2);
    h_set(scene,6,h_str((const char*)sine_bytes,sizeof sine_bytes));
    h_set(root,SK_SCENE,scene);
    h_set(dust,0,h_bytes(384));h_set(dust,1,0);
    h_set(root,SK_DUST,dust);
    sk_level(root);
}
void sim_step(uint32_t mask){
    collect();
    sk_step(root,mask&511999u);
    sequence++;
}
int sim_snapshot(U *dst){return snapshot_write(dst,root,sequence);}
int sim_save(U *dst){
    collect();
    H b=ks_pack(h_get(root,SK_M));
    if(!ref(b))return 0;
    CHECK(h_len(b)==32);
    memcpy(dst,ptr(b),32);
    h_set(root,SK_NOTICE,120);
    return 32;
}
int sim_load(const U *src){
    if(h_get(h_get(root,SK_M),M_MODE)!=0)return 0;
    collect();
    H m=ks_open(h_str((const char*)src,32));
    if(!ref(m))return 0;
    h_set(root,SK_M,m);h_set(root,SK_SAVE,1);
    sk_level(root);
    return 1;
}
int64_t sim_field(int i){
    if(i<0 || i>=M_STATE || !snap_scalar(i))return 0;
    return h_get(h_get(root,SK_M),i);
}
int64_t sim_summary(int i){
    H m=h_get(root,SK_M);
    return i==0?mo_total(m):i==1?mo_falls(m):i==2?mo_time(m):0;
}

#ifndef SIM_NO_MAIN
static int reply(const U *data,int n){
    U size[4];snap_put32(size,n);
    return fwrite(size,1,4,stdout)==4 && fwrite(data,1,n,stdout)==(size_t)n && fflush(stdout)==0;
}
int main(void){
#ifdef _WIN32
    if(_setmode(_fileno(stdin),_O_BINARY)==-1 || _setmode(_fileno(stdout),_O_BINARY)==-1)return 1;
#endif
    U wire[SNAP_MAX],cmd[4];
    sim_init();
    if(!reply(wire,sim_snapshot(wire)))return 1;
    for(;;){
        size_t read_bytes=fread(cmd,1,4,stdin);
        if(!read_bytes && feof(stdin))return 0;
        if(read_bytes!=4)return 2;
        uint32_t mask=cmd[0]|(uint32_t)cmd[1]<<8|(uint32_t)cmd[2]<<16|(uint32_t)cmd[3]<<24;
        int size;
        if(mask==0x80000000u)size=sim_save(wire);
        else if(mask==0x40000000u){
            if(fread(wire,1,32,stdin)!=32)return 2;
            wire[0]=sim_load(wire);size=1;
        }else{
            if(mask&~511999u)return 2;
            sim_step(mask);
            size=sim_snapshot(wire);
        }
        if(!reply(wire,size))return 1;
    }
}
#endif
