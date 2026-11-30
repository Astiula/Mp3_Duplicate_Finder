#include <jni.h>
#include <chromaprint.h>
#include <cstdint>
extern "C" JNIEXPORT jlong JNICALL Java_pl_kondar_mp3duplicatefinder_Chromaprint_create(JNIEnv*, jobject, jint rate, jint channels) {
 auto *c = chromaprint_new(CHROMAPRINT_ALGORITHM_DEFAULT);
 if (!c) return 0;
 if (!chromaprint_start(c,rate,channels)) { chromaprint_free(c); return 0; }
 return reinterpret_cast<jlong>(c);
}
extern "C" JNIEXPORT jboolean JNICALL Java_pl_kondar_mp3duplicatefinder_Chromaprint_feed(JNIEnv* env,jobject,jlong h,jshortArray samples) {
 auto *p=env->GetShortArrayElements(samples,nullptr);
 if (!p) return JNI_FALSE;
 int ok=chromaprint_feed(reinterpret_cast<ChromaprintContext*>(h),p,env->GetArrayLength(samples));
 env->ReleaseShortArrayElements(samples,p,JNI_ABORT);
 return ok != 0;
}
extern "C" JNIEXPORT jstring JNICALL Java_pl_kondar_mp3duplicatefinder_Chromaprint_finish(JNIEnv* env,jobject,jlong h) {
 auto *c=reinterpret_cast<ChromaprintContext*>(h); char *fp=nullptr;
 if (!chromaprint_finish(c) || !chromaprint_get_fingerprint(c,&fp)) return nullptr;
 auto result=env->NewStringUTF(fp); chromaprint_dealloc(fp); return result;
}
extern "C" JNIEXPORT void JNICALL Java_pl_kondar_mp3duplicatefinder_Chromaprint_destroy(JNIEnv*,jobject,jlong h) {
 chromaprint_free(reinterpret_cast<ChromaprintContext*>(h));
}
