/* S3D1, independent snapshots. Include after engine/runtime.h.
 * SNAPSHOT_CLIENT only installs decoded state and static drawing resources. */
#ifndef SKY_SNAPSHOT_H
#define SKY_SNAPSHOT_H
enum { SNAP_MAX = 1316 };
static const int snap_keys[11]={SK_TICK,SK_YAW,SK_FLAG,SK_BEST,SK_RECORD,
    SK_HEADING,SK_IRIS,SK_NOTICE,SK_SAVE,SK_ATLAS,SK_REST};
static const int snap_pairs[5]={2,2,13,0,3};
static const int snap_tiles[5][3]={{3,9},{3,22},{0},{0},{1,6,10}};
static int snap_scalar(int k){
    return k!=M_ROAD && k!=M_SCORES && k!=M_LAYOUTS && k!=M_FERRIES;
}
static int snap_tile(int stage,int i){ return stage==2 ? i+1 : snap_tiles[stage][i]; }
static int snap_bytes(H n){return n<32?(int)n*12:384;}
#ifdef SNAPSHOT_CLIENT
static H snapshot_empty_motion(void){
    H m=h_list(M_STATE);
    for(int i=0;i<M_STATE;i++)h_set(m,i,0);
    h_set(m,M_LAYOUTS,h_list(5)); h_set(m,M_FERRIES,h_list(5)); h_set(m,M_SCORES,h_list(5));
    return m;
}
static uint32_t snap_u32(const U *p){
    return p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;
}
static int snap_take(const U **p,const U *end,H *out){
    uint64_t u=0;
    for(int bit=0;bit<42 && *p<end;bit+=7){
        unsigned b=*(*p)++;
        u|=(uint64_t)(b&127)<<bit;
        if(b<128){
            if(bit && !b)return 0;
            *out=(H)(u>>1)^-(H)(u&1);
            return 1;
        }
    }
    return 0;
}
static void snap_room(H a,H m,H road,int stage){
    H rooms=h_get(a,SK_ROOMS),room=h_get(rooms,stage),s=h_get(a,SK_SCENE);
    if(h_kind(room)!=3){
        room=h_list(3);
        h_set(room,0,sk_sky(stage)); h_set(room,1,sk_world_ink(stage));
        H meshes=stage==2?ch_make(s,m):h_list(h_len(road));
        if(stage!=2 && stage!=3)
            for(int i=0;i<h_len(road);i++)h_set(meshes,i,sk_island(s,road,i,stage));
        h_set(room,2,meshes);
        h_set(rooms,stage,room);
    }
    h_set(a,SK_SKY,h_get(room,0)); h_set(a,SK_INK,h_get(room,1));
    h_set(a,SK_ISLES,h_get(room,2)); h_set(a,SK_STAGE,stage);
    h_set4(h_get(a,SK_CACHE),28,255);
}
static int snapshot_apply(H a,const U *wire,int size){
    if(size<32 || size>SNAP_MAX || snap_u32(wire)!=0x31443353u)return 0;
    int stage=wire[5];
    if(stage>4 || wire[4]>4)return 0;
    const U *p=wire+32,*end=wire+size;
    H v[M_STATE],score[5],camera[11],extra[11],tile[13][2],count;
    /* Decode the entire body into scratch first. No partial state on short input. */
#define SNAP_TAKE(x) do {if(!snap_take(&p,end,&(x)))return 0;} while(0)
    for(int k=0;k<M_STATE;k++)if(snap_scalar(k))SNAP_TAKE(v[k]);
    for(int i=0;i<5;i++)SNAP_TAKE(score[i]);
    for(int i=0;i<11;i++)SNAP_TAKE(camera[i]);
    for(int i=0;i<11;i++)SNAP_TAKE(extra[i]);
    for(int i=0;i<snap_pairs[stage];i++)for(int j=0;j<2;j++)SNAP_TAKE(tile[i][j]);
    SNAP_TAKE(count);
#undef SNAP_TAKE
    if(count<0 || end-p!=snap_bytes(count))return 0;
    if(v[M_STAGE]!=stage || v[M_MODE]!=wire[4] || v[M_GEMS]!=wire[7] ||
       v[M_X]!=(int32_t)snap_u32(wire+16) || v[M_Y]!=(int32_t)snap_u32(wire+20) ||
       v[M_Z]!=(int32_t)snap_u32(wire+24) || v[M_ORBIT]!=(wire[28]+256*wire[29]) ||
       v[M_PITCH]!=(int16_t)(wire[30]+256*wire[31]))return 0;
    static const int lengths[5]={24,27,15,36,15};
    if(v[M_LAST]<0 || v[M_LAST]>=lengths[stage] || v[M_HOME]<0 || v[M_HOME]>=lengths[stage] ||
       v[M_FLOOR]<-1 || v[M_FLOOR]>=lengths[stage] || v[M_PORTAL]<-1 || v[M_PORTAL]>4)return 0;
    H m=h_get(a,SK_M), layouts=h_get(m,M_LAYOUTS), road=h_get(layouts,stage);
    if(h_kind(road)!=3){road=_course(stage);h_set(layouts,stage,road);}
    h_set(m,M_ROAD,road);
    for(int k=0;k<M_STATE;k++)if(snap_scalar(k))h_set(m,k,v[k]);
    for(int i=0;i<5;i++)h_set(h_get(m,M_SCORES),i,score[i]);
    for(int i=0;i<11;i++){
        h_set(h_get(a,SK_CAM),i,camera[i]);
        h_set(a,snap_keys[i],extra[i]);
    }
    for(int i=0;i<snap_pairs[stage];i++){
        H t=h_get(road,snap_tile(stage,i));
        h_set(t,stage==2?15:0,tile[i][0]);h_set(t,stage==2?16:2,tile[i][1]);
    }
    H dust=h_get(a,SK_DUST);
    h_set(dust,1,count);
    memcpy(ptr(h_get(dust,0)),p,snap_bytes(count));
    if(h_get(a,SK_STAGE)!=stage || h_kind(h_get(h_get(a,SK_ROOMS),stage))!=3)
        snap_room(a,m,road,stage);
    return 1;
}
#else
static void snap_put32(U *p,uint32_t x){
    for(int i=0;i<4;i++)p[i]=(U)(x>>(8*i));
}
static U *snap_var(U *p,H n){
    CHECK(n>=-(1LL<<41) && n<(1LL<<41));
    uint64_t u=((uint64_t)n<<1)^-(uint64_t)(n<0);
    while(u>=128){*p++=(U)(128|(u&127));u>>=7;}
    *p++=(U)u;
    return p;
}
static int snapshot_write(U *wire,H a,uint32_t sequence){
    H m=h_get(a,SK_M),road=h_get(m,M_ROAD),dust=h_get(a,SK_DUST),n=h_get(dust,1);
    int stage=h_get(m,M_STAGE);
    CHECK(stage>=0 && stage<5 && n>=0);
    snap_put32(wire,0x31443353u);
    wire[4]=h_get(m,M_MODE);wire[5]=stage;wire[6]=mo_total(m);wire[7]=h_get(m,M_GEMS);
    snap_put32(wire+8,mo_falls(m));snap_put32(wire+12,sequence);
    for(int i=0;i<3;i++)snap_put32(wire+16+4*i,h_get(m,i));
    snap_put32(wire+28,(uint16_t)h_get(m,M_ORBIT)|((uint32_t)h_get(m,M_PITCH)<<16));
    U *p=wire+32;
    for(int k=0;k<M_STATE;k++)if(snap_scalar(k))p=snap_var(p,h_get(m,k));
    for(int i=0;i<5;i++)p=snap_var(p,h_get(h_get(m,M_SCORES),i));
    for(int i=0;i<11;i++)p=snap_var(p,h_get(h_get(a,SK_CAM),i));
    for(int i=0;i<11;i++)p=snap_var(p,h_get(a,snap_keys[i]));
    for(int i=0;i<snap_pairs[stage];i++){
        int index=snap_tile(stage,i);
        if(stage!=2)CHECK(h_get(h_get(h_get(m,M_FERRIES),stage),i)==index);
        H t=h_get(road,index);
        p=snap_var(p,h_get(t,stage==2?15:0)); p=snap_var(p,h_get(t,stage==2?16:2));
    }
    p=snap_var(p,n);
    memcpy(p,ptr(h_get(dust,0)),snap_bytes(n));
    return (int)(p-wire)+snap_bytes(n);
}
#endif
#endif
