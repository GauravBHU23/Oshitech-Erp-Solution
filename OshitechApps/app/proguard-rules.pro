# Oshitech ERP Release / Play Store R8 Rules

# Kotlinx Serialization
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** {
    *** Companion;
}
-keepclasseswithmembers class kotlinx.serialization.json.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-keep,includedescriptorclasses class in.oshitech.erp.**$$serializer { *; }
-keepclassmembers class in.oshitech.erp.** {
    *** Companion;
}
-keepclasseswithmembers class in.oshitech.erp.** {
    kotlinx.serialization.KSerializer serializer(...);
}

# OkHttp
-dontwarn okhttp3.**
-dontwarn okio.**
-dontwarn javax.annotation.**
-keepnames class okhttp3.internal.publicsuffix.PublicSuffixDatabase

# Preserve BuildConfig
-keep class in.oshitech.erp.BuildConfig { *; }

# Preserve Firebase Messaging service
-keep class in.oshitech.erp.core.notifications.OshitechFirebaseMessagingService { *; }

# Preserve source line numbers for Play Console crash symbolication
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
