#include "similarity.h"
#include <algorithm>
#include <bit>
extern "C" API double finder_similarity(double da,const uint32_t* a,int na,double db,const uint32_t* b,int nb) {
 if(!a || !b || na<=0 || nb<=0) return 0;
 if(da>0 && db>0 && std::min(da,db)/std::max(da,db)<0.72) return 0;
 int shorter=std::min(na,nb), shiftmax=std::min(8,std::max(na,nb)-1);
 double best=0;
 for(int shift=-shiftmax;shift<=shiftmax;++shift){
 int sa=std::max(0,shift),sb=std::max(0,-shift),n=std::min(na-sa,nb-sb);
 if(n<=0 || n<std::max(8,int(shorter*0.70))) continue;
 uint64_t matching=0;
 for(int k=0;k<n;++k) matching+=32-std::popcount(a[sa+k]^b[sb+k]);
 best=std::max(best,matching/(32.0*n));
 }
 return best;
}
