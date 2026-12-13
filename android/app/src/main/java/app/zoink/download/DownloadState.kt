package app.zoink.download

import kotlinx.coroutines.flow.MutableStateFlow

/**
 * İndirme servisinin UI'a yansıttığı tek işlik durum (MVP kuyruk = 1 iş;
 * bkz. plan §3.4). Servis yazdıkça Ana ekran ilerlemeyi buradan okur.
 */
sealed interface DownloadState {
    data object Idle : DownloadState

    /** percent null ise belirsiz (toplam boyut bilinmiyor) ilerleme. */
    data class Running(
        val percent: Int?,
        val statusLabel: String,
        val fileLabel: String,
    ) : DownloadState

    data class Done(val message: String) : DownloadState
    data class Failed(val message: String) : DownloadState
    data object Cancelled : DownloadState
}

object DownloadBus {
    val state = MutableStateFlow<DownloadState>(DownloadState.Idle)

    fun reset() {
        state.value = DownloadState.Idle
    }
}
