# Keep Retrofit, Gson, API DTO models, and Room entities
-keep class com.civicresolve.app.data.model.** { *; }
-keep class com.civicresolve.app.data.local.** { *; }

-dontwarn retrofit2.**
-keepattributes Signature,InnerClasses,EnclosingMethod
-keepattributes RuntimeVisibleAnnotations,RuntimeVisibleParameterAnnotations
-keepclassmembers,allowshrinking,allowobfuscation interface * {
    @retrofit2.http.* <methods>;
}
-dontwarn okhttp3.**
-dontwarn okio.**
