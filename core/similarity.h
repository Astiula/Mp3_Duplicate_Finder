#pragma once
#include <stdint.h>
#ifdef _WIN32
#ifdef mp3finder_core_EXPORTS
#define API __declspec(dllexport)
#else
#define API __declspec(dllimport)
#endif
#else
#define API __attribute__((visibility("default")))
#endif
extern "C" API double finder_similarity(double da,const uint32_t* a,int na,double db,const uint32_t* b,int nb);
