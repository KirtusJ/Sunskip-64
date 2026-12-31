/* White-box physics and ownership checks. Unlike world.py, this file may
 * place actors directly to arrange simultaneous edge cases. */
#define DUO_NO_MAIN
#include "../server/duet.c"

static void on_tile(int i, int index) {
    H m=bird(i),tile=mo_ledge(m,index);
    h_set(m,M_FLOOR,index);
    h_set(m,M_LAST,index);
    for(int k=0;k<3;++k) {
        h_set(m,k,h_get(tile,k));
        h_set(m,M_VX+k,0);
    }
}

static void below_world(int i) {
    h_set(bird(i),M_FLOOR,-1);
    h_set(bird(i),M_Y,-2000);
}

static void verify(void) {
    static const int same[]={
        M_STAGE,M_MODE,M_TICK,M_FALLS,M_BITS,M_GEMS,M_MAX,M_ROAD,M_BANK,
        M_LOST,M_CLEAR,M_SCORES,M_CLOCK,M_BELLS,M_LAYOUTS,M_FERRIES,
        PS_SEALS,M_MEDALS,M_EGGS,M_NOVA,M_PRISM,CH_BEST,CH_ESCORT
    };
    for(unsigned k=0;k<sizeof same/sizeof *same;++k)
        CHECK(h_get(bird(0),same[k])==h_get(bird(1),same[k]));
    CHECK(actor(0)!=actor(1) && bird(0)!=bird(1));
    CHECK(h_get(actor(0),SK_CAM)!=h_get(actor(1),SK_CAM));
    CHECK(h_get(actor(0),SK_DUST)!=h_get(actor(1),SK_DUST));
    CHECK(h_get(bird(0),M_CLOCK)==team.time);
    CHECK(h_get(bird(0),M_TICK)==team.attempt);
    CHECK(h_get(bird(0),M_BITS)==team.bits);
    H score=0,bits=0;
    for(int s=0;s<5;++s)score+=mo_score(bird(0),s);
    for(uint32_t k=team.bits;k;k&=k-1)bits++;
    CHECK(score==team.bank && score<=40);
    CHECK(bits==h_get(bird(0),M_GEMS) && bits==team.credited[0]+team.credited[1]);
    CHECK(mo_total(bird(0))<=40);
    CHECK(mo_falls(bird(0))==team.falls+team.past_falls);
    U body[DUO_MAX];
    int n=duo_snapshot(body);
    CHECK(n>=24+64 && n<=DUO_MAX);
}

static void test_collection(void) {
    duo_init();enter(0);
    on_tile(0,1);on_tile(1,1);
    duo_tick(0,0);
    CHECK(team.bits==2 && team.credited[0]==1 && !team.credited[1]);
    CHECK(h_get(bird(0),M_POP)>0 && h_get(bird(1),M_POP)==0);
    on_tile(0,2);on_tile(1,2);
    duo_tick(0,0);
    CHECK(team.bits==6 && team.credited[0]==1 && team.credited[1]==1);
    CHECK(h_get(bird(0),M_POP)==0 && h_get(bird(1),M_POP)>0);
    on_tile(0,4);on_tile(1,5);
    duo_tick(0,0);
    CHECK(team.bits==54 && team.credited[0]==2 && team.credited[1]==2);
    CHECK(h_get(bird(0),M_HOME)==0 && h_get(bird(1),M_HOME)==5);
    below_world(1);
    duo_tick(0,0);
    CHECK(team.falls==1 && h_get(bird(0),M_FLOOR)==4 && h_get(bird(1),M_FLOOR)==5);
    below_world(0);below_world(1);
    duo_tick(0,0);
    CHECK(team.bits==54 && team.falls==3);
    CHECK(h_get(bird(0),M_FLOOR)==0 && h_get(bird(1),M_FLOOR)==5);
    /* P2 finishes while P1 collects. The bank must include P1's crystal. */
    on_tile(0,8);on_tile(1,10);
    duo_tick(0,0);
    CHECK(team.mode==3 && team.bank==5 && team.clears==1);
    CHECK(team.credited[0]==3 && team.credited[1]==2);
    verify();
    duo_tick(0,32);
    CHECK(team.past_falls==3 && !team.falls && !team.bits && team.stage==0);
    on_tile(0,10);on_tile(1,1);
    duo_tick(0,0);
    CHECK(team.mode==3 && team.bank==5 && mo_total(bird(1))==5);
    duo_tick(128,0);
    CHECK(team.stage==3 && team.bank==5 && team.past_falls==3);
    verify();
}

static void test_ferry(void) {
    for(int tile=3;tile<=9;tile+=6) {
        duo_init();enter(0);
        on_tile(0,tile);on_tile(1,tile);
        int axis=h_get(mo_ledge(bird(0),tile),10);
        H origin=h_get(bird(0),axis);
        h_set(bird(1),axis,origin+100);
        for(int t=1;t<=240;++t) {
            H last=h_get(bird(0),axis);
            duo_tick(0,0);
            H position=h_get(mo_ledge(bird(0),tile),axis);
            CHECK(llabs(position-last)==6);
            CHECK(h_get(bird(0),axis)==position && h_get(bird(1),axis)==position+100);
            CHECK(team.attempt==t && team.time==t);
            verify();
        }
        CHECK(h_get(bird(0),axis)==origin);
    }
}

static void test_controls(void) {
    duo_init();
    duo_tick(256,4);
    CHECK(h_get(bird(0),M_ORBIT)!=0 && h_get(bird(1),M_ORBIT)==0);
    CHECK(h_get(bird(0),M_Z)==-2500 && h_get(bird(1),M_Z)>-2500);
    duo_tick(64,64);
    CHECK(team.mode==2 && team.time==1);
    H map=h_get(actor(0),SK_ATLAS);
    duo_tick(512,0);
    CHECK(h_get(actor(0),SK_ATLAS)!=map && h_get(actor(1),SK_ATLAS)==0);
    duo_tick(0,128);
    CHECK(team.mode==1 && team.time==1);
    enter(1);
    duo_tick(32,2048);
    CHECK(team.stage==3 && team.mode==1);
    verify();
}

static void test_chute(void) {
    duo_init();enter(2);
    put_both(CH_BEST,1200);
    h_set(bird(0),CH_LIGHTS,3);
    h_set(bird(1),CH_LIGHTS,4);
    team.attempt=team.time=999;
    h_set(bird(1),CH_POS,CH_LENGTH-1);
    duo_tick(0,0);
    CHECK(team.mode==3 && team.clears==4);
    CHECK(h_get(bird(0),CH_BEST)==1000);
    CHECK(h_get(bird(0),CH_LIGHTS)==7 && h_get(bird(1),CH_LIGHTS)==7);
    CHECK(h_get(bird(1),CH_ESCORT)==1);
    verify();
}

static uint32_t random_mask(void) {
    static uint32_t state=0x450201;
    state^=state<<13;
    state^=state>>17;
    state^=state<<5;
    return state & ALLOWED & ~(32u|64u|2048u);
}

static void test_stress(void) {
    duo_init();
    for(int s=0;s<5;++s) {
        enter(s);
        for(int t=0;t<20000;++t) {
            if(t%97==0)collect_from(0); /* Deliberately relocate both actors. */
            if(team.stage!=s || team.mode!=1)enter(s);
            uint32_t a=random_mask();
            uint32_t b=random_mask();
            duo_tick(a,b);
            verify();
        }
    }
    CHECK(team.sequence==100000 && collections>=1030);
    printf("PASS 100000 dual-input ticks, %u heap relocations\n",collections);
}

int main(void) {
    test_collection();
    test_ferry();
    test_controls();
    test_chute();
    puts("PASS claims, checkpoints, respawn, finish, bank, ferry, controls, chute");
    test_stress();
    return 0;
}
