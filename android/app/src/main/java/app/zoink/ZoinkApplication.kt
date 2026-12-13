package app.zoink

import android.app.Application
import app.zoink.data.NewPipeInit

/** Uygulama açılışında NewPipeExtractor'ı OkHttp indirme katmanıyla başlatır. */
class ZoinkApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        // Analiz anında da (bir kez) çağrılır; burada olası ağa bağımlı olmayan
        // erken kurulum yapılır. Başarısız olursa uygulama yine de açılır;
        // ilk analizde hata kullanıcıya Türkçe gösterilir.
        runCatching { NewPipeInit.init() }
    }
}
