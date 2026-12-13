package app.zoink.ui

import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.Image
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.List
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.unit.dp
import app.zoink.R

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
 * Faz A iskeleti: tek aktivite, basit state ile üç sekme.
 * Gerçek çıkarma/indirme BU FAZDA YOK — sahte video verisi üretilmez,
 * arayüz dürüst placeholder'dır (motor Faz B'de bağlanacak).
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

    var url by remember { mutableStateOf(initialUrl) }
    var selectedMode by remember { mutableStateOf(Mode.VIDEO) }
    var analyzeAttempted by remember { mutableStateOf(false) }
    var analyzed by remember { mutableStateOf(false) }

    val trimmed = url.trim()
    val videoId = remember(trimmed) { YoutubeUrl.extractVideoId(trimmed) }
    val showError = analyzeAttempted && trimmed.isNotEmpty() && videoId == null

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
                analyzed = false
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
                        analyzed = false
                    }
                },
                modifier = Modifier.weight(1f)
            ) {
                Text("Yapıştır")
            }

            Button(
                onClick = {
                    analyzeAttempted = true
                    analyzed = videoId != null
                },
                enabled = trimmed.isNotEmpty(),
                modifier = Modifier.weight(1f)
            ) {
                Text("Analiz Et")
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
                    onClick = { if (mode.enabled) selectedMode = mode },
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
            text = "Altyazı ve Kapak bu fazda pasif; sonraki fazlarda açılacak.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        if (analyzed && videoId != null) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant
                )
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = Icons.Filled.Check,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary
                        )
                        Text(
                            text = "Link doğrulandı",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold,
                            modifier = Modifier.padding(start = 8.dp)
                        )
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "Video kimliği: $videoId",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "Sonuç motoru Faz B'de bağlanacak: başlık, süre, kapak ve " +
                            "format bilgileri bu fazda gösterilmez; indirme henüz yoktur.",
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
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
