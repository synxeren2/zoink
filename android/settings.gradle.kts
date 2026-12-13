pluginManagement {
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        // Google'ın Maven Central aynası: repo.maven.apache.org'daki 429
        // rate-limit'lerine karşı dayanıklılık (CI runner IP'leri).
        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2") }
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2") }
        mavenCentral()
        // NewPipeExtractor yalnızca JitPack'te yayımlanır (TeamNewPipe).
        maven { url = uri("https://jitpack.io") }
    }
}

rootProject.name = "Zoink"
include(":app")
