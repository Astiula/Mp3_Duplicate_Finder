#include "similarity.h"
#include <array>
int main(){
 std::array<uint32_t,32> a{},b{};
 b.fill(0xffffffffu);
 if(finder_similarity(100,a.data(),32,100,a.data(),32)!=1) return 1;
 if(finder_similarity(100,a.data(),32,100,b.data(),32)!=0) return 2;
 if(finder_similarity(100,a.data(),32,50,a.data(),32)!=0) return 3;
 if(finder_similarity(100,nullptr,0,100,b.data(),32)!=0) return 4;
 return 0;
}
