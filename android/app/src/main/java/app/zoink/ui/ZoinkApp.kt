package app.zoink.ui

import android.Manifest
import android.content.ClipboardManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.List
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import app.zoink.R
import app.zoink.data.NewPipeAnalyzer
import app.zoink.domain.FormatOption
import app.zoink.domain.FormatSelector
import app.zoink.domain.UserError
import app.zoink.domain.VideoInfo
import app.zoink.domain.formatDuration
import app.zoink.download.DownloadBus
import app.zoink.download.DownloadService
import app.zoink.download.DownloadState
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

private enum class Tab(val label: String) {
    ANALYZE("Ana"),
    QUEUE("Kuyruk"),
    HISTORY("Geçmiş")
}

private enum class Mode(val label: String, val enabled: Boolean) {
    VIDEO("Video", enabled = true),
    AUDIO("Ses", enabled = true),
    SUBTITLE("Altyazı", enabled = false),
    COVER("Kapak", enabled = false)
}

/**
 * Faz B: tek aktivite, basit state ile üç sekme. Ana ekran gerçek motora
 * bağlıdır (NewPipeExtractor analizi + ön-plan servisli indirme); Kuyruk ve
 * Geçmiş bu fazda hâlâ boş durumdur (Faz D).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ZoinkApp(initialUrl: String = "") {
    var selectedTab by remember { mutableStateOf(Tab.ANALYZE) }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Image(
                            painter = painterResource(id = R.drawable.ic_zoink_cat),
                            contentDescription = "zoink maskotu",
                            modifier = Modifier.size(32.dp)
                        )
                        Text(
                            text = "zoink.",
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold,
                            modifier = Modifier.padding(start = 10.dp)
                        )
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background,
                    titleContentColor = MaterialTheme.colorScheme.onBackground
                )
            )
        },
        bottomBar = {
            NavigationBar(containerColor = MaterialTheme.colorScheme.surfaceVariant) {
                Tab.entries.forEach { tab ->
                    NavigationBarItem(
                        selected = selectedTab == tab,
                        onClick = { selectedTab = tab },
                        icon = {
                            Icon(
                                imageVector = when (tab) {
                                    Tab.ANALYZE -> Icons.Filled.Home
                                    Tab.QUEUE -> Icons.Filled.List
                                    Tab.HISTORY -> Icons.Filled.DateRange
                                },
                                contentDescription = tab.label
                            )
                        },
                        label = { Text(tab.label) },
                        colors = androidx.compose.material3.NavigationBarItemDefaults.colors(
                            selectedIconColor = MaterialTheme.colorScheme.onPrimary,
                            selectedTextColor = MaterialTheme.colorScheme.primary,
                            indicatorColor = MaterialTheme.colorScheme.primary,
                            unselectedIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
                            unselectedTextColor = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    )
                }
            }
        }
    ) { innerPadding: PaddingValues ->
        // İçerik, Scaffold'ın verdiği padding'i (üst/alt barlar) uygular.
        val contentModifier = Modifier
            .fillMaxSize()
            .padding(innerPadding)

        when (selectedTab) {
            Tab.ANALYZE -> AnalyzeScreen(
                initialUrl = initialUrl,
                modifier = contentModifier
            )
            Tab.QUEUE -> EmptyStateScreen(
                title = "Henüz bir şey yok",
                description = "Kuyruk boş. Analiz edilen linkler burada sıraya girecek; " +
                    "sonuç motoru Faz B'de bağlanacak.",
                modifier = contentModifier
            )
            Tab.HISTORY -> EmptyStateScreen(
                title = "Henüz bir şey yok",
                description = "Henüz indirilen bir şey yok. Tamamlanan indirmeler burada listelenecek; " +
                    "sonuç motoru Faz B'de bağlanacak.",
                modifier = contentModifier
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AnalyzeScreen(
    initialUrl: String,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var url by remember { mutableStateOf(initialUrl) }
    var selectedMode by remember { mutableStateOf(Mode.VIDEO) }
    var analyzeAttempted by remember { mutableStateOf(false) }
    var analyzing by remember { mutableStateOf(false) }
    var result by remember { mutableStateOf<VideoInfo?>(null) }
    var resultError by remember { mutableStateOf<String?>(null) }
    var selectedOptionId by remember { mutableStateOf<String?>(null) }
    var pendingDownload by remember { mutableStateOf<Pair<FormatOption, String>?>(null) }

    val downloadState by DownloadBus.state.collectAsState()
    val isDownloading = downloadState is DownloadState.Running

    val trimmed = url.trim()
    val videoId = remember(trimmed) { YoutubeUrl.extractVideoId(trimmed) }
    val showError = analyzeAttempted && trimmed.isNotEmpty() && videoId == null

    fun startDownload(option: FormatOption, title: String) {
        ContextCompat.startForegroundService(
            context,
            DownloadService.newIntent(context, option, title),
        )
    }

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {
        // İzin verilmese de indirme bildirimden bağımsız sürebilir; yine de başlat.
        val pending = pendingDownload
        pendingDownload = null
        if (pending != null) startDownload(pending.first, pending.second)
    }

    fun onDownloadClick(option: FormatOption, title: String) {
        val needsPermission = Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS,
            ) != PackageManager.PERMISSION_GRANTED
        if (needsPermission) {
            pendingDownload = option to title
            permissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        } else {
            startDownload(option, title)
        }
    }

    fun analyze() {
        val id = videoId ?: return
        analyzing = true
        resultError = null
        result = null
        selectedOptionId = null
        scope.launch {
            try {
                val info = NewPipeAnalyzer().analyze("https://www.youtube.com/watch?v=$id")
                result = info
                selectedOptionId = FormatSelector.defaultOption(
                    info.options,
                    preferAudio = selectedMode == Mode.AUDIO,
                )?.id
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                resultError = UserError.fromThrowable(e)
            } finally {
                analyzing = false
            }
        }
    }

    Column(
        modifier = modifier
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = "Linki yapıştır. Zoink'la.",
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold
        )
        Text(
            text = "YouTube linkini aşağıya yapıştır, modu seç, Analiz Et'e bas.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        OutlinedTextField(
            value = url,
            onValueChange = { newValue ->
                url = newValue
                result = null
                resultError = null
                selectedOptionId = null
            },
            modifier = Modifier.fillMaxWidth(),
            label = { Text("YouTube linki yapıştır") },
            placeholder = { Text("https://www.youtube.com/watch?v=...") },
            singleLine = true,
            isError = showError,
            supportingText = {
                when {
                    showError -> Text(
                        text = "Geçerli bir YouTube linki değil gibi görünüyor. " +
                            "watch, shorts veya youtu.be linki yapıştır.",
                        color = MaterialTheme.colorScheme.error
                    )
                    videoId != null -> Text("Video kimliği bulundu: $videoId")
                    else -> Text("watch, shorts ve youtu.be linkleri desteklenir.")
                }
            },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri)
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            OutlinedButton(
                onClick = {
                    val pasted = readClipboardText(context)
                    if (!pasted.isNullOrBlank()) {
                        url = pasted.trim()
                        result = null
                        resultError = null
                        selectedOptionId = null
                    }
                },
                modifier = Modifier.weight(1f)
            ) {
                Text("Yapıştır")
            }

            Button(
                onClick = {
                    analyzeAttempted = true
                    analyze()
                },
                enabled = trimmed.isNotEmpty() && !analyzing,
                modifier = Modifier.weight(1f)
            ) {
                Text(if (analyzing) "Analiz ediliyor..." else "Analiz Et")
            }
        }

        // Mod çipleri: Video/Ses aktif; Altyazı/Kapak bu fazda pasif placeholder.
        Text(
            text = "Mod",
            style = MaterialTheme.typography.titleSmall,
            fontWeight = FontWeight.SemiBold
        )
        Row(
            modifier = Modifier.horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Mode.entries.forEach { mode ->
                val selected = selectedMode == mode
                FilterChip(
                    selected = selected,
                    onClick = {
                        if (mode.enabled) {
                            selectedMode = mode
                            val info = result
                            if (info != null) {
                                selectedOptionId = FormatSelector.defaultOption(
                                    info.options,
                                    preferAudio = mode == Mode.AUDIO,
                                )?.id
                            }
                        }
                    },
                    enabled = mode.enabled,
                    label = { Text(mode.label) },
                    leadingIcon = if (selected && mode.enabled) {
                        {
                            Icon(
                                imageVector = Icons.Filled.Check,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp)
                            )
                        }
                    } else {
                        null
                    },
                    colors = FilterChipDefaults.filterChipColors(
                        labelColor = MaterialTheme.colorScheme.onSurface,
                        selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                        selectedContainerColor = MaterialTheme.colorScheme.primary
                    )
                )
            }
        }
        Text(
            text = "Altyazı ve Kapak Faz D/v2'de açılacak.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        if (analyzing) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant
                )
            ) {
                Row(
                    modifier = Modifier.padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    CircularProgressIndicator(modifier = Modifier.size(22.dp))
                    Text(
                        text = "Link analiz ediliyor...",
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(start = 12.dp)
                    )
                }
            }
        }

        val errorText = resultError
        if (errorText != null) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant
                )
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text(
                        text = errorText,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.error
                    )
                    Spacer(modifier = Modifier.height(10.dp))
                    OutlinedButton(onClick = { analyze() }) {
                        Text("Tekrar dene")
                    }
                }
            }
        }

        val info = result
        if (info != null) {
            // Sonuç kartı: küçük resim yerine degrade yer tutucu (Coil Faz D).
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant
                )
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(110.dp)
                            .background(
                                Brush.linearGradient(
                                    listOf(ZoinkLime, Color(0xFF60A5FA))
                                )
                            )
                            .padding(12.dp),
                        contentAlignment = Alignment.BottomStart
                    ) {
                        Text(
                            text = formatDuration(info.durationSec),
                            style = MaterialTheme.typography.labelLarge,
                            fontWeight = FontWeight.Bold,
                            color = ZoinkBackground
                        )
                    }
                    Spacer(modifier = Modifier.height(12.dp))
                    Text(
                        text = info.title,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 3,
                        overflow = TextOverflow.Ellipsis
                    )
                    if (info.uploader.isNotBlank()) {
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = info.uploader,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "Süre: ${formatDuration(info.durationSec)}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            info.notes.forEach { note ->
                Text(
                    text = note,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Text(
                text = "Format seç",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold
            )

            val visibleOptions = info.options.filter { option ->
                if (selectedMode == Mode.AUDIO) !option.isVideo else option.isVideo
            }
            val effectiveId = selectedOptionId?.takeIf { id ->
                visibleOptions.any { it.id == id }
            } ?: visibleOptions.firstOrNull()?.id
            val effectiveOption = visibleOptions.firstOrNull { it.id == effectiveId }

            if (visibleOptions.isEmpty()) {
                Text(
                    text = "Seçili mod için uygun format yok.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            } else {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 340.dp)
                ) {
                    items(visibleOptions, key = { it.id }) { option ->
                        val selected = option.id == effectiveId
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { selectedOptionId = option.id }
                                .padding(vertical = 6.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            RadioButton(
                                selected = selected,
                                onClick = { selectedOptionId = option.id }
                            )
                            Column(
                                modifier = Modifier
                                    .weight(1f)
                                    .padding(start = 6.dp)
                            ) {
                                Text(
                                    text = option.label,
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
                                    maxLines = 2,
                                    overflow = TextOverflow.Ellipsis
                                )
                                Text(
                                    text = option.detailLabel,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    maxLines = 2,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                        }
                    }
                }
            }

            Button(
                onClick = {
                    val option = effectiveOption ?: return@Button
                    onDownloadClick(option, info.title)
                },
                enabled = effectiveOption != null && !isDownloading,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("İndir")
            }
        }

        when (val state = downloadState) {
            is DownloadState.Running -> {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text(
                            text = state.statusLabel,
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = state.fileLabel,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        val percent = state.percent
                        if (percent != null) {
                            LinearProgressIndicator(
                                progress = percent / 100f,
                                modifier = Modifier.fillMaxWidth()
                            )
                        } else {
                            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                        }
                        Spacer(modifier = Modifier.height(10.dp))
                        OutlinedButton(
                            onClick = {
                                context.startService(DownloadService.cancelIntent(context))
                            }
                        ) {
                            Text("İptal et")
                        }
                    }
                }
            }
            is DownloadState.Done -> {
                StatusCard(message = state.message, isError = false)
            }
            is DownloadState.Failed -> {
                StatusCard(message = state.message, isError = true)
            }
            DownloadState.Cancelled -> {
                StatusCard(message = "İndirme iptal edildi.", isError = false)
            }
            DownloadState.Idle -> Unit
        }
    }
}

@Composable
private fun StatusCard(message: String, isError: Boolean) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant
        )
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = if (isError) MaterialTheme.colorScheme.error
                else MaterialTheme.colorScheme.onSurface
            )
            Spacer(modifier = Modifier.height(10.dp))
            OutlinedButton(onClick = { DownloadBus.reset() }) {
                Text("Kapat")
            }
        }
    }
}

@Composable
private fun EmptyStateScreen(
    title: String,
    description: String,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.padding(horizontal = 24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Image(
            painter = painterResource(id = R.drawable.ic_zoink_cat),
            contentDescription = "zoink maskotu",
            modifier = Modifier.size(96.dp)
        )
        Spacer(modifier = Modifier.height(16.dp))
        Text(
            text = title,
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.SemiBold
        )
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = description,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

private fun readClipboardText(context: Context): String? {
    val clipboard =
        context.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
            ?: return null
    val clip = clipboard.primaryClip ?: return null
    if (clip.itemCount == 0) return null
    val uriText = clip.getItemAt(0).coerceToText(context)?.toString()
    return uriText?.takeIf { it.isNotBlank() }
}
