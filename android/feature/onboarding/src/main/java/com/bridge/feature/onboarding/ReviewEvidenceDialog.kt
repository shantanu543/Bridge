package com.bridge.feature.onboarding

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import androidx.compose.foundation.Image
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

@Composable
internal fun ReviewEvidenceDialog(state: CommunityState, viewModel: CommunityViewModel) {
    val preview = state.evidencePreview ?: return
    val context = LocalContext.current
    var zoom by remember(preview) { mutableFloatStateOf(1f) }
    var offset by remember(preview) { mutableStateOf(Offset.Zero) }
    var page by remember(preview) { mutableIntStateOf(0) }
    val rendered by produceState<Result<Pair<Bitmap, Int>>?>(null, preview, page) {
        value = null
        value = withContext(Dispatchers.IO) { runCatching {
            val (attachment, bytes) = preview
            require(bytes.size <= 2 * 1024 * 1024) { "Evidence exceeds the preview limit." }
            if (attachment.contentType == "application/pdf") {
                val file = File.createTempFile("review-evidence-", ".pdf", context.cacheDir)
                try {
                    file.writeBytes(bytes)
                    ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY).use { descriptor ->
                        PdfRenderer(descriptor).use { renderer ->
                            renderer.openPage(page).use { pdfPage ->
                                val scale = minOf(1200f / pdfPage.width, 1600f / pdfPage.height)
                                val bitmap = Bitmap.createBitmap((pdfPage.width * scale).toInt().coerceAtLeast(1), (pdfPage.height * scale).toInt().coerceAtLeast(1), Bitmap.Config.ARGB_8888)
                                bitmap.eraseColor(android.graphics.Color.WHITE)
                                pdfPage.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                                bitmap to renderer.pageCount
                            }
                        }
                    }
                } finally { file.delete() }
            } else {
                require(attachment.contentType in listOf("image/png", "image/jpeg")) { "Unsupported evidence format." }
                val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
                require(options.outWidth > 0 && options.outHeight > 0) { "Image could not be decoded." }
                options.inJustDecodeBounds = false
                options.inSampleSize = 1
                while (maxOf(options.outWidth, options.outHeight) / options.inSampleSize > 1600) options.inSampleSize *= 2
                (BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options) ?: error("Image could not be decoded.")) to 1
            }
        } }
    }
    AlertDialog(onDismissRequest = viewModel::closeReviewEvidence,
        title = { Text(preview.first.name) },
        text = { Column {
            Text("Private report evidence")
            val result = rendered
            if (result == null) CircularProgressIndicator()
            result?.onSuccess { (bitmap, pages) ->
                Box(Modifier.fillMaxWidth().height(320.dp).clipToBounds().pointerInput(preview, page) {
                    detectTransformGestures { _, pan, factor, _ ->
                        zoom = (zoom * factor).coerceIn(1f, 4f)
                        offset = if (zoom == 1f) Offset.Zero else offset + pan
                    }
                }) {
                    Image(bitmap.asImageBitmap(), contentDescription = "Attachment evidence, page ${page + 1}", modifier = Modifier.fillMaxSize().graphicsLayer {
                        scaleX = zoom; scaleY = zoom; translationX = offset.x; translationY = offset.y
                    })
                }
                TextButton(onClick = { zoom = 1f; offset = Offset.Zero }) { Text("Pinch to zoom · Reset view") }
                if (pages > 1) Row {
                    TextButton(enabled = page > 0, onClick = { page--; zoom = 1f; offset = Offset.Zero }) { Text("Previous") }
                    Text("${page + 1}/$pages")
                    TextButton(enabled = page + 1 < pages, onClick = { page++; zoom = 1f; offset = Offset.Zero }) { Text("Next") }
                }
            }?.onFailure { Text("Evidence could not be previewed.", color = MaterialTheme.colorScheme.error) }
        } },
        confirmButton = { TextButton(onClick = viewModel::closeReviewEvidence) { Text("Close") } })
}
