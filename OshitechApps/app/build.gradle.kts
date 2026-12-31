import java.util.Properties
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.google.services)
}

val keystorePropsFile = rootProject.file("keystore.properties")
val keystoreProps = Properties().apply {
    if (keystorePropsFile.exists()) {
        keystorePropsFile.inputStream().use(::load)
    }
}

android {
    namespace = "in.oshitech.erp"
    compileSdk = 35

    defaultConfig {
        applicationId = "in.oshitech.erp"
        minSdk = 26
        targetSdk = 35
        versionCode = 5
        versionName = "1.0.4"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        vectorDrawables {
            useSupportLibrary = true
        }

        // Dual backend URLs: FastAPI (/fast-api) + Django (/)
        val fastApiProp = (project.findProperty("fastApiBaseUrl") as String?)
            ?: (project.findProperty("apiBaseUrl") as String?)
            ?: "https://oshitech.in/fast-api"
        val djangoProp = (project.findProperty("djangoBaseUrl") as String?)
            ?: "https://oshitech.in"
        // Public Cloudflare Turnstile site key (never place secret key in the app)
        val turnstileProp = (project.findProperty("turnstileSiteKey") as String?)
            ?: "0x4AAAAAAGVNAgKwlMFEKCtd"
        val webBaseUrlProp = (project.findProperty("webBaseUrl") as String?) ?: "https://oshitech.in"

        buildConfigField("String", "TURNSTILE_SITE_KEY", "\"$turnstileProp\"")
        buildConfigField("String", "WEB_BASE_URL", "\"$webBaseUrlProp\"")
        buildConfigField("String", "FASTAPI_BASE_URL", "\"$fastApiProp\"")
        buildConfigField("String", "DJANGO_BASE_URL", "\"$djangoProp\"")
        buildConfigField("String", "API_BASE_URL", "\"$djangoProp\"")
    }

    signingConfigs {
        getByName("debug") {
            enableV1Signing = true
            enableV2Signing = true
            enableV3Signing = true
            enableV4Signing = false
        }
        if (keystorePropsFile.exists()) {
            create("release") {
                storeFile = rootProject.file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
                enableV1Signing = true
                enableV2Signing = true
                enableV3Signing = true
                enableV4Signing = false
            }
        }
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
            isMinifyEnabled = false
            // Default to live oshitech.in so debug APK shows real website data out of the box.
            // For local dev servers pass: -PdjangoBaseUrl=https://10.0.2.2:8443 -PfastApiBaseUrl=https://10.0.2.2:8443/fast-api
            val debugFastApi = (project.findProperty("fastApiBaseUrl") as String?)
                ?: (project.findProperty("apiBaseUrl") as String?)
                ?: "https://oshitech.in/fast-api"
            val debugDjango = (project.findProperty("djangoBaseUrl") as String?)
                ?: "https://oshitech.in"
            val debugTurnstile = (project.findProperty("turnstileSiteKey") as String?)
                ?: "0x4AAAAAAGVNAgKwlMFEKCtd"
            buildConfigField("String", "FASTAPI_BASE_URL", "\"$debugFastApi\"")
            buildConfigField("String", "DJANGO_BASE_URL", "\"$debugDjango\"")
            buildConfigField("String", "API_BASE_URL", "\"$debugDjango\"")
            buildConfigField("String", "TURNSTILE_SITE_KEY", "\"$debugTurnstile\"")
        }
        create("staging") {
            initWith(getByName("release"))
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-staging"
            isDebuggable = false
            val stagingFastApi = (project.findProperty("stagingFastApiBaseUrl") as String?)
                ?: "https://staging.oshitech.in/fast-api"
            val stagingDjango = (project.findProperty("stagingDjangoBaseUrl") as String?)
                ?: "https://staging.oshitech.in"
            buildConfigField("String", "FASTAPI_BASE_URL", "\"$stagingFastApi\"")
            buildConfigField("String", "DJANGO_BASE_URL", "\"$stagingDjango\"")
            buildConfigField("String", "API_BASE_URL", "\"$stagingDjango\"")
            matchingFallbacks += listOf("release")
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            signingConfig = if (keystorePropsFile.exists()) {
                signingConfigs.getByName("release")
            } else {
                signingConfigs.getByName("debug")
            }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }

    bundle {
        language { enableSplit = true }
        density { enableSplit = true }
        abi { enableSplit = true }
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.core.splashscreen)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)

    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.datastore.preferences)
    implementation(libs.androidx.biometric)
    implementation(libs.androidx.fragment.ktx)
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.serialization.json)

    implementation(libs.okhttp)
    implementation(libs.okhttp.logging)
    implementation(libs.coil.compose)
    implementation(libs.coil.svg)
    implementation(libs.zxing.core)
    implementation(libs.zxing.embedded)

    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    debugImplementation(libs.androidx.compose.ui.tooling)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
}
