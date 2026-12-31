// Thin, Sunskip-specific runtime for the generated Humboldt subset.
// Values are integers, nil, or tagged references. Collection only happens
// between exported calls when the root set is explicit.
#include <stdint.h>
#include <stddef.h>
#include "render/heliograph.h"
typedef long long H;
typedef uint8_t U;
#define H_NIL INT64_MIN
#ifdef __wasm__
#define API(x) __attribute__((export_name(#x)))
#define CHECK(x) do{if(!(x)){fault=__LINE__;__builtin_trap();}}while(0)
void *memcpy(void *d,const void*s,size_t n){__builtin_memcpy(d,s,n);return d;}
void *memmove(void *d,const void*s,size_t n){__builtin_memmove(d,s,n);return d;}
void *memset(void*d,int v,size_t n){__builtin_memset(d,v,n);return d;}
#else
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define API(x)
#define CHECK(x) do{if(!(x)){fprintf(stderr,"fault %d: %s\n",__LINE__,#x);abort();}}while(0)
#endif
static volatile int fault;
API(errorLine) int errorLine(void){return fault;}
#define TAG 0x5100000000000000LL
#ifndef SPACE
#define SPACE (48*1024*1024)
#endif
static _Alignas(16) U heap[2][SPACE];
static unsigned used,side,collections;
static H root,asset;
typedef struct {H next,owner;U *p;int n,k;} Obj;
static inline int ref(H v){return (v>>56)==0x51;}
static inline Obj *obj(H v){return (Obj*)(uintptr_t)(v^TAG);}
static inline H h_kind(H v){return ref(v)?obj(v)->k:v==H_NIL?0:1;}
static inline H h_len(H v){CHECK(ref(v));return obj(v)->n;}
static inline U *ptr(H v){CHECK(ref(v));return obj(v)->p;}
static H alloc_obj(int k,int n,int size){
 unsigned total=(sizeof(Obj)+size+7)&~7u;
 CHECK(size>=0 && n>=0 && total<=SPACE-used);
 Obj *o=(Obj*)(heap[side]+used);used+=total;
 o->next=o->owner=0;o->p=(U*)(o+1);o->k=k;o->n=n;
 return TAG^(H)(uintptr_t)o;
}
static H h_list(H n){CHECK(n>=0&&n<=SPACE/8);H a=alloc_obj(3,n,n*8);H *p=(H*)ptr(a);for(int i=0;i<n;i++)p[i]=H_NIL;return a;}
static H h_bytes(H n){CHECK(n>=0&&n<=SPACE);H a=alloc_obj(2,n,n);memset(ptr(a),0,n);return a;}
static H h_str(const char*s,int n){H v=alloc_obj(2,n,n);memcpy(ptr(v),s,n);return v;}
static H h_slice(H v,H i,H j){
 CHECK(i>=0&&i<=j&&j<=h_len(v)&&h_kind(v)==2);
 H a=alloc_obj(2,j-i,0);obj(a)->p=ptr(v)+i;obj(a)->owner=v;return a;
}
static inline H h_get(H v,H i){CHECK((uint64_t)i<(uint64_t)h_len(v));return obj(v)->k==3?((H*)ptr(v))[i]:ptr(v)[i];}
static inline H h_set(H v,H i,H x){CHECK((uint64_t)i<(uint64_t)h_len(v));if(obj(v)->k==3)((H*)ptr(v))[i]=x;else ptr(v)[i]=x;return x;}
static inline H h_eq(H a,H b){
 if(a==b)return 1;
 if(h_kind(a)!=2||h_kind(b)!=2||h_len(a)!=h_len(b))return 0;
 for(int i=0;i<h_len(a);i++)if(ptr(a)[i]!=ptr(b)[i])return 0;
 return 1;
}
static H h_join(int n,H *vs){
 H len=0;for(int i=0;i<n;i++)len+=h_len(vs[i]);
 H a=alloc_obj(2,len,len);U *p=ptr(a);
 for(int i=0;i<n;i++){int size=h_len(vs[i]);memcpy(p,ptr(vs[i]),size);p+=size;}
 return a;
}
static H h_stop(int n,H *vs){
#ifndef __wasm__
 for(int i=0;i<n;i++)fwrite(ptr(vs[i]),1,h_len(vs[i]),stderr);
#endif
 CHECK(0);return 0;
}
static inline H h_paste(H a,H start,H b){
 CHECK(start>=0&&start<=h_len(a)-h_len(b));
 memmove(ptr(a)+start,ptr(b),h_len(b));return a;
}
static inline H h_find(H a,H c,H i){for(;i<h_len(a);i++)if(h_get(a,i)==c)break;return i;}
static inline H h_signed(H n,H bits){return (H)((uint64_t)n<<(64-bits))>>(64-bits);}
static inline H h_wmul(H a,H b){return a*b;}
static H h_decimal(H a){char buf[32];int n=32;uint64_t x=a<0?-a:a;do{buf[--n]='0'+x%10;x/=10;}while(x);if(a<0)buf[--n]='-';return h_str(buf+n,32-n);}
#define ACCESS(N,T) \
static inline H h_get##N(H v,H i){T x;CHECK(i>=0&&i<=h_len(v)-N);memcpy(&x,ptr(v)+i,N);return x;} \
static inline H h_set##N(H v,H i,H a){T x=a;CHECK(i>=0&&i<=h_len(v)-N);memcpy(ptr(v)+i,&x,N);return a;}
ACCESS(2,uint16_t)
ACCESS(4,uint32_t)
ACCESS(8,uint64_t)
#ifdef CLIENT_VIEW
#include "../client/imports.h"
#else
static H h_helio_validate(H a){return 1;}
static H h_helio_draw(H f,H c,H m){CHECK(0);return 0;}
static H h_helio_twice(H out,H f,H spec){CHECK(0);return 0;}
#endif
#ifdef SKY_SIM_HEADER
#include SKY_SIM_HEADER
#elif defined(CLIENT_VIEW)
#include "../client/view-game.h"
#else
#include "humboldt/game.h"
#endif
static H move_live(H v){
 if(!ref(v))return v;
 Obj *o=obj(v);if(o->next)return o->next;
 int bytes=o->n*(o->k==3?8:1);
 H a=o->next=alloc_obj(o->k,o->n,o->owner?0:bytes);
 if(o->owner){H base=move_live(o->owner);obj(a)->owner=base;obj(a)->p=ptr(base)+(o->p-ptr(o->owner));}
 else if(o->k==2)memcpy(ptr(a),o->p,bytes);
 else for(int i=0;i<o->n;i++)h_set(a,i,move_live(h_get(v,i)));
 return a;
}
static void collect_from(unsigned threshold){
 if(used<threshold)return;
 side^=1;used=0;collections++;
 for(unsigned i=0;i<sizeof(h_lit)/sizeof(H);i++)h_lit[i]=move_live(h_lit[i]);
 root=move_live(root);
}
static void collect(void){collect_from(SPACE-SPACE/4);}
