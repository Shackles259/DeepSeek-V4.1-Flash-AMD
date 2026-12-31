// SPDX-License-Identifier: MIT
// Local scheduler exercise. Deliberately smaller pools give more ticket interleavings.
// All accessed arrays are private to this test. No model, GPU, or RPC is used.
#include "ds4_hsw_duo.hpp"
#include <vector>
#include <cstdlib>
#include <cstdint>
#include <cstdio>
using namespace maya::ds4;
using namespace std;
int main() {
    Pool p(3,{},5000), s(4,{},5000);
    auto dispatch=[&](int n,const function<void(int)>* j){
        p.start(n,j[0]);s.start(n,j[1]);p.help();p.wait();s.wait();
    };
    auto check=[](bool pass){if(!pass)abort();};
    int trials=0,done=0;
    for(int ne=1;ne<=12;ne++){
        bool one=ne==1;
        hsw::Bands g(ne,1152,one?32:36,one?8:12,one?256:288);
        hsw::Bands d(ne,2560,one?48:40,16,one?512:384);
        for(auto b:{g,d}){
            vector<int> count(ne),cover(ne*b.rows);
            auto inspect=[&](int cp,int e,int f,int t){
                check(e>=0&&e<ne&&cp==0&&0<=f&&f<t&&t<=b.rows);
                count[e]++;
                for(int r=f;r<t;r++)check(cover[e*b.rows+r]++==0);
            };
            for(int j=0;j<b.jobs;j++)b.run(0,j,inspect);
            for(int i=0;i<ne;i++)check(count[i]==b.count(i));
            for(int n:cover)check(n==1);
        }
        vector<int> a(2*ne*1152),b(2*ne*2560),ready(ne);
        for(int k=1;k<=192;k++){
            int key=trials+1;
            auto gate=[&](int cp,int e,int f,int t){
                if((f+e+k*3+cp*13)%61==0)this_thread::yield();
                fill(a.begin()+(cp*ne+e)*1152+f,a.begin()+(cp*ne+e)*1152+t,key);
            };
            auto q=[&](int e){
                check(ready[e]!=key);
                for(int cp:{0,1})for(int i=0;i<1152;i++)check(a[(cp*ne+e)*1152+i]==key);
                if((e+k)%7==0)this_thread::yield();
                ready[e]=key;
            };
            auto down=[&](int cp,int e,int f,int t){
                check(ready[e]==key);
                fill(b.begin()+(cp*ne+e)*2560+f,b.begin()+(cp*ne+e)*2560+t,key);
            };
            hsw::run<12>(ne,g,d,gate,q,down,dispatch);
            for(int r:ready)check(r==key);
            for(int n:b)check(n==key);
            trials++;done+=ne;
        }
    }
    printf("verified shapes 1..12, %d batches, %d joins\n",trials,done);
}
