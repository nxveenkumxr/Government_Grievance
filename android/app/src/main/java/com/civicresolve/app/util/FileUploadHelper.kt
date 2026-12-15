package com.civicresolve.app.util

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.provider.OpenableColumns
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.ResponseBody
import java.io.ByteArrayOutputStream
import java.io.File

object FileUploadHelper {

    fun textPart(value: String): RequestBody =
        value.toRequestBody("text/plain".toMediaTypeOrNull())

    /**
     * Reads and prepares a multipart upload off the main thread.
     * Images are scaled down to max 1600px and JPEG-compressed (82%) for fast mobile uploads.
     */
    suspend fun uriToMultipartPart(
        context: Context,
        uri: Uri,
        fieldName: String
    ): MultipartBody.Part? = withContext(Dispatchers.IO) {
        val resolver = context.contentResolver
        val mimeType = resolver.getType(uri) ?: "application/octet-stream"
        var fileName = queryFileName(context, uri) ?: "attachment_${System.currentTimeMillis()}"
        val rawBytes = resolver.openInputStream(uri)?.use { it.readBytes() } ?: return@withContext null

        val (finalBytes, finalMime) = if (mimeType.startsWith("image/") && rawBytes.size > 220_000) {
            compressImage(rawBytes) ?: (rawBytes to mimeType)
        } else {
            rawBytes to mimeType
        }
        if (finalMime == "image/jpeg" && !fileName.endsWith(".jpg", true) && !fileName.endsWith(".jpeg", true)) {
            fileName = "${fileName.substringBeforeLast('.')}.jpg"
        }

        val body = finalBytes.toRequestBody(finalMime.toMediaTypeOrNull())
        MultipartBody.Part.createFormData(fieldName, fileName, body)
    }

    private fun compressImage(rawBytes: ByteArray): Pair<ByteArray, String>? {
        return try {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeByteArray(rawBytes, 0, rawBytes.size, bounds)
            var sample = 1
            val maxDim = 1600
            while (bounds.outWidth / sample > maxDim || bounds.outHeight / sample > maxDim) {
                sample *= 2
            }
            val decodeOpts = BitmapFactory.Options().apply { inSampleSize = sample }
            val bmp = BitmapFactory.decodeByteArray(rawBytes, 0, rawBytes.size, decodeOpts) ?: return null
            val out = ByteArrayOutputStream()
            bmp.compress(Bitmap.CompressFormat.JPEG, 82, out)
            bmp.recycle()
            out.toByteArray() to "image/jpeg"
        } catch (_: Exception) {
            null
        }
    }

    fun queryFileName(context: Context, uri: Uri): String? {
        context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
            val nameIdx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (cursor.moveToFirst() && nameIdx >= 0) {
                return cursor.getString(nameIdx)
            }
        }
        return uri.lastPathSegment
    }

    /** Save an API ResponseBody into cache/exports and open or share it via FileProvider. */
    fun saveAndOpenFile(
        context: Context,
        body: ResponseBody,
        fileName: String,
        mimeType: String
    ): Boolean {
        return try {
            val exportDir = File(context.cacheDir, "exports").apply { mkdirs() }
            val outFile = File(exportDir, fileName)
            body.byteStream().use { input ->
                outFile.outputStream().use { output -> input.copyTo(output) }
            }
            val uri = FileProvider.getUriForFile(
                context,
                "${context.packageName}.fileprovider",
                outFile
            )
            val viewIntent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, mimeType)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            if (viewIntent.resolveActivity(context.packageManager) != null) {
                context.startActivity(viewIntent)
            } else {
                val shareIntent = Intent(Intent.ACTION_SEND).apply {
                    type = mimeType
                    putExtra(Intent.EXTRA_STREAM, uri)
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                context.startActivity(Intent.createChooser(shareIntent, "Open / Save $fileName"))
            }
            true
        } catch (_: Exception) {
            false
        }
    }
}
