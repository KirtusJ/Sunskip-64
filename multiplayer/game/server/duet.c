/* Sunskip Palace: one co-op world, two sets of movement and camera state.
 * This is the room's native authority. It owns no sockets or wall clock.
 * Input is one simultaneous pair of held masks per host-issued tick. */
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#define SPACE (1024*1024)
#define SKY_SIM_HEADER "../server/sim-game.h"
#include "../engine/runtime.h"
#include "sine.h"
#include "snapshot.h"

enum { DUO_MAX=24+2*SNAP_MAX, ALLOWED=511999 };
static struct {
    uint32_t sequence, bits, credited[2];
    H stage, mode, time, attempt, bank, clears, falls, past_falls;
} team;

/* Root[0] and root[1] keep the actor records alive through the moving
 * collection. Both point to the same course table, score table, set of
 * moving platforms and road. No H object handle survives collect in C. */
static H actor(int i){ return h_get(root,i); }
static H bird(int i){ return h_get(actor(i),SK_M); }
static void put_both(int field,H value){
    h_set(bird(0),field,value);
    h_set(bird(1),field,value);
}
static void share_flags(int field){
    put_both(field,h_get(bird(0),field)|h_get(bird(1),field));
}
static void publish_team(void){
    put_both(M_MODE,team.mode); put_both(M_TICK,team.attempt);
    put_both(M_CLOCK,team.time); put_both(M_CLEAR,team.clears);
    put_both(M_BANK,team.bank); put_both(M_BITS,team.bits);
    put_both(M_GEMS,team.credited[0]+team.credited[1]);
    put_both(M_FALLS,team.falls); put_both(M_LOST,team.past_falls);
}
static void enter(H stage){
    team.past_falls+=team.falls;
    team.falls=team.attempt=team.bits=team.credited[0]=team.credited[1]=0;
    team.mode=1;team.stage=stage;
    for(int i=0;i<2;++i){
        H a=actor(i),m=bird(i);
        _begin_course(m,stage);
        /* The lead lane in a course follows the solo route. The partner
         * starts to its right, still within reach of the first crystal. */
        H offset=stage==3?(i?400:-400):400*i;
        if(stage==2){
            h_set(m,CH_EDGE,offset);ch_place(m,ch_path(m));
            h_set(m,M_VX,0);h_set(m,M_VZ,0);
        }else h_set(m,M_X,h_get(m,M_X)+offset);
        ps_clear(m);
        h_set(h_get(a,SK_DUST),1,0);
        h_set(a,SK_REST,0);h_set(a,SK_IRIS,team.sequence?12:0);
        sk_level(a);
    }
    publish_team();
}
static void duo_init(void){
    used=side=collections=fault=0;
    memset(&team,0,sizeof team);
    h_literals();
    root=h_list(2);
    H scene=h_list(7);
    h_set(scene,6,h_str((const char*)sine_bytes,sizeof sine_bytes));
    for(int i=0;i<2;++i){
        H a=h_list(34),m=mo_new(),dust=h_list(2);
        for(int j=0;j<34;++j)h_set(a,j,0);
        h_set(root,i,a);h_set(a,SK_M,m);
        h_set(a,SK_SCENE,scene);h_set(a,SK_CAM,h_list(11));
        h_set(dust,0,h_bytes(384));h_set(dust,1,0);h_set(a,SK_DUST,dust);
        if(i){
            h_set(m,M_LAYOUTS,h_get(bird(0),M_LAYOUTS));
            h_set(m,M_SCORES,h_get(bird(0),M_SCORES));
            h_set(m,M_FERRIES,h_get(bird(0),M_FERRIES));
        }
    }
    enter(3);
}

/* _ferries computes the new positions from the shared attempt clock. It
 * carries its own rider, so apply the very same displacement to rider B. */
static void tide(void){
    H b=bird(1),floor=h_get(b,M_FLOOR),tile=0,axis=0,before=0;
    if(floor>=0){
        H t=mo_ledge(b,floor);
        if(h_get(t,7)==1){tile=t;axis=h_get(t,10);before=h_get(t,axis);}
    }
    _ferries(bird(0));
    if(tile)h_set(b,axis,h_get(b,axis)+h_get(tile,axis)-before);
}
static void decay(H m,int k){
    if(h_get(m,k)>0)h_set(m,k,h_get(m,k)-1);
}
/* The walking, landing, collection, flight and chute operations are the
 * native Humboldt-derived functions. Finish and portal requests commit
 * only after both players have acted on the same prior ownership mask. */
static int move_bird(H m,H keys,H hit){
    for(int j=M_POP;j<=M_OOPS;++j)decay(m,j);
    decay(m,M_HATCH);decay(m,M_MEDAL_POP);decay(m,M_NOTICE);
    decay(m,M_CHIME);decay(m,M_SPRING);
    if(team.stage==2){
        _sticks(m,keys,hit);
        return ch_step(m,keys,hit)!=0;
    }
    if(hit&16){h_set(m,M_BUFFER,9);h_set(m,M_ACTION,keys&16399);}
    _orbit(m,keys,hit);
    _walk(m,keys,hit);
    _lift(m);
    if(h_get(m,M_BEAT)){
        decay(m,M_BEAT);
        if(!h_get(m,M_BEAT))h_set(m,M_CHAIN,0);
    }
    if(team.stage==3)_court_bounds(m);
    _land(m);
    if(team.stage==3){
        H previous=h_get(m,M_PORTAL);
        _court(m); /* May propose a different room in this actor's record. */
        if(previous!=h_get(m,M_PORTAL))h_set(m,M_NOTICE,0);
    }else if(h_get(m,M_Y)<-1550){
        h_set(m,M_FALLS,h_get(m,M_FALLS)+1);
        _spawn(m);h_set(m,M_OOPS,35);
    }else{
        _collect(m);
        return h_get(mo_ledge(m,h_get(m,M_LAST)),5)==3;
    }
    return 0;
}
static void awards(void){
    uint32_t bids[2];
    for(int i=0;i<2;++i)bids[i]=(uint32_t)h_get(bird(i),M_BITS)&~team.bits;
    uint32_t remaining=bids[0]|bids[1];
    while(remaining){
        uint32_t bit=remaining&-remaining;
        int tie=(bids[0]&bids[1]&bit)!=0;
        int winner=tie?(int)((team.credited[0]+team.credited[1])&1):!!(bids[1]&bit);
        team.bits|=bit;
        team.credited[winner]++;
        if(tie && !(bids[1-winner]&~bit)){
            h_set(bird(1-winner),M_POP,0);h_set(bird(1-winner),M_PRIZE,-1);
        }
        remaining^=bit;
    }
}
static void follow(int i,H keys,H oldhome,int fell,int won){
    H a=actor(i),m=bird(i);
    if(keys||team.mode!=1||h_get(m,M_FLOOR)<0||h_get(m,M_VX)||h_get(m,M_VZ)||team.stage==2)
        h_set(a,SK_REST,0);
    else h_set(a,SK_REST,h_get(a,SK_REST)+1);
    cm_tick(h_get(a,SK_DUST),m,fell);
    decay(a,SK_FLAG);decay(a,SK_IRIS);
    if(h_get(m,M_HOME)>oldhome&&team.stage!=3)h_set(a,SK_FLAG,64);
    sk_follow(a,m,fell||team.attempt<2);
    sk_prism(m,h_get(a,SK_CAM));
    if(won&&team.mode==4){
        if(!h_get(a,SK_BEST)||mo_total(m)>h_get(a,SK_RECORD)||
                (mo_total(m)==h_get(a,SK_RECORD)&&team.time<h_get(a,SK_BEST)))
            h_set(a,SK_BEST,team.time);
        h_set(a,SK_RECORD,sk_max(h_get(a,SK_RECORD),mo_total(m)));
    }
}
static void duo_tick(uint32_t left,uint32_t right){
    collect();
    team.sequence++;
    H keys[2]={left,right},hit[2],home[2];
    for(int i=0;i<2;++i){
        H m=bird(i);
        hit[i]=keys[i]&~h_get(m,M_PREV);
        h_set(m,M_PREV,keys[i]);
        home[i]=h_get(m,M_HOME);
    }
    H edge=hit[0]|hit[1];
    if((edge&2048)||(team.mode>=3&&(edge&144))){enter(3);return;}
    if(edge&32){enter(team.stage);return;}
    if(team.mode==2){
        if(edge&192){team.mode=1;put_both(M_MODE,1);}
        else for(int i=0;i<2;++i){
            H a=actor(i),view=h_get(a,SK_ATLAS);
            H yaw=view&1023,tilt=view>>10;
            if(hit[i]&256)yaw-=128;
            if(hit[i]&512)yaw+=128;
            if(hit[i]&1024)tilt=(tilt+1)%3;
            h_set(a,SK_ATLAS,tilt*1024+(yaw&1023));
        }
        return;
    }
    if(team.mode==1&&(edge&64)){
        team.mode=2;put_both(M_MODE,2);
        for(int i=0;i<2;++i)h_set(actor(i),SK_ATLAS,h_get(bird(i),M_ORBIT)+(team.stage==4?1024:0));
        return;
    }
    for(int i=0;i<2;++i)h_set(actor(i),SK_TICK,h_get(actor(i),SK_TICK)+1);
    if(team.mode>=3){
        for(int i=0;i<2;++i)follow(i,keys[i],home[i],0,0);
        return;
    }
    if(team.stage!=2)for(int i=0;i<2;++i)if((hit[i]&128)&&!(keys[i]&768))_look(bird(i));
    ++team.attempt;++team.time;
    put_both(M_TICK,team.attempt);put_both(M_CLOCK,team.time);
    if(team.stage!=2&&team.stage!=3)tide();
    int finished=0,fell[2],target=3;
    for(int i=0;i<2;++i){
        H m=bird(i);
        finished|=move_bird(m,keys[i],hit[i]);
        fell[i]=h_get(m,M_FALLS)>team.falls;
        if(team.stage==3 && target==3)target=(int)h_get(m,M_STAGE);
    }
    share_flags(M_BELLS);share_flags(M_NOVA);share_flags(M_EGGS);
    share_flags(M_MEDALS);share_flags(M_PRISM);
    if(target!=3){enter(target);return;}
    team.falls+=fell[0]+fell[1];
    if(team.stage==2){
        share_flags(CH_LIGHTS); share_flags(CH_HALOS);share_flags(CH_STARS);
        if(h_get(bird(0),CH_LIGHTS)==7)put_both(CH_ESCORT,1);
        H a=h_get(bird(0),CH_BEST),b=h_get(bird(1),CH_BEST);
        put_both(CH_BEST,!a?b:(!b||a<b?a:b));
    }
    awards();publish_team();
    if(finished){
        _seal(bird(0));
        team.clears=h_get(bird(0),M_CLEAR);
        team.mode=h_get(bird(0),M_MODE);
        team.bank=h_get(bird(0),M_BANK);
        publish_team();
    }
    for(int i=0;i<2;++i)ps_tick(bird(i),fell[i]);
    share_flags(PS_SEALS);
    for(int i=0;i<2;++i)follow(i,keys[i],home[i],fell[i],finished);
}
static int duo_snapshot(U *buf){
    CHECK(h_get(bird(0),M_ROAD)==h_get(bird(1),M_ROAD));
    CHECK(h_get(bird(0),M_STAGE)==team.stage && h_get(bird(1),M_STAGE)==team.stage);
    CHECK(h_get(bird(0),M_SCORES)==h_get(bird(1),M_SCORES));
    CHECK(team.credited[0]+team.credited[1]<=13);
    memcpy(buf,"DUO1",4);
    int n=snapshot_write(buf+24,actor(0),team.sequence);
    int m=snapshot_write(buf+24+n,actor(1),team.sequence);
    snap_put32(buf+4,n);snap_put32(buf+8,m);snap_put32(buf+12,team.bits);
    snap_put32(buf+16,team.credited[0]);snap_put32(buf+20,team.credited[1]);
    return 24+n+m;
}
#ifndef DUO_NO_MAIN
static uint32_t read32(const U *p){
    return p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;
}
int main(void){
#ifdef _WIN32
    if(_setmode(_fileno(stdin),_O_BINARY)==-1 || _setmode(_fileno(stdout),_O_BINARY)==-1)return 1;
#endif
    U out[4+DUO_MAX],in[8];
    duo_init();
    for(;;){
        int n=duo_snapshot(out+4);snap_put32(out,n);
        if(fwrite(out,1,n+4,stdout)!=(size_t)n+4||fflush(stdout))return 1;
        size_t got=fread(in,1,8,stdin);
        if(!got&&feof(stdin))return 0;
        if(got!=8)return 2;
        uint32_t l=read32(in),r=read32(in+4);
        if((l|r)&~(uint32_t)ALLOWED)return 2;
        duo_tick(l,r);
    }
}
#endif
