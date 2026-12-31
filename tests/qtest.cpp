// SPDX-License-Identifier: MIT
#include <immintrin.h>
#define GGML_COMMON_DECL_CPP
#include "ggml-common.h"
#include "ds4_hsw_q8.hpp"
#include "ds4_gguf_cpu.hpp"
#include "ggml-cpu.h"
#include <vector>
#include <random>
#include <cstdio>
#include <chrono>
#include <algorithm>
#include <cmath>
using namespace std; namespace gg=maya::ds4::gguf;
int main(){
 if(!__builtin_cpu_supports("avx2")){fprintf(stderr,"This parity test requires AVX2.\n");return 77;}
 ggml_cpu_init();
 gg::IqCpu f;string error;if(!gg::iq_cpu_fmt(16,18,5120,2304,f,error))return 4;
 mt19937 r(112856); int trials=0;
 vector<float> d(5200); vector<unsigned char> a(6500),b(6500);
 for(int n:{256,2304,5120}){
   for(int k=0;k<6000;k++){
    float* x=d.data()+(k%8);
    float scale=ldexp(1.f,k%129-64);
    for(int j=0;j<n;j++)x[j]=float((int)(r()%8193)-4096)*scale;
    for(int j=0;j<n;j+=256){
     if(k%12==0)fill(x+j,x+j+256,-0.f);
     if(k%12==1){x[j+(r()%128)]=6000*scale;x[j+128+(r()%128)]=-6000*scale;}
     if(k%12==2){x[j+(r()%128)]=-6000*scale;x[j+128+(r()%128)]=6000*scale;}
     if(k%12==3){x[j]=127.0f;for(int p=1;p<256;p++)x[j+p]=float((p%254)-127)+.5f;}
    }
    fill(a.begin(),a.end(),0x95);b=a;
    gg::iq_cpu_quant(f.gu_act,x,n,a.data()+4);
    if(!maya::ds4::hsw::quant8(x,n,b.data()+4))return 3;
    if(a!=b){ auto j=mismatch(a.begin(),a.end(),b.begin()).first-a.begin();printf("bad k=%d n=%d idx=%ld %d %d\n",k,n,j,a[j],b[j]);return 1;}
    ++trials;
   }
   for(int m=0;m<2;m++){
    vector<double> t;
    for(int round=0;round<15;round++){
     auto start=chrono::steady_clock::now();
     for(int k=0;k<450;k++){
      auto x=d.data()+k%8;
      if(m==0)gg::iq_cpu_quant(f.gu_act,x,n,a.data());else if(!maya::ds4::hsw::quant8(x,n,a.data()))return 3;
      asm volatile(""::"r"(a.data()):"memory");
     }
     t.push_back(chrono::duration<double,micro>(chrono::steady_clock::now()-start).count()/450);
    }
    sort(t.begin(),t.end());printf("n=%d mode=%d us=%.4f\n",n,m,t[7]);
   }
 }
 for (float v:{ldexp(1.f,-125),INFINITY,NAN}){
    fill(d.begin(),d.end(),0.f);d[983]=v;
    if(maya::ds4::hsw::quant8(d.data(),2304,b.data()))return 5;
 }
 printf("%d exact rows, 3 special fallbacks\n",trials);
}
