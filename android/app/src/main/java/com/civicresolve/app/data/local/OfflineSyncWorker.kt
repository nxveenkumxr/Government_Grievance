package com.civicresolve.app.data.local

import android.content.Context
import android.net.Uri
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.civicresolve.app.data.model.ApiErrorParser
import com.civicresolve.app.data.remote.ApiClient
import com.civicresolve.app.util.FileUploadHelper
import com.civicresolve.app.util.NotificationHelper

class OfflineSyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val dao = CivicDatabase.getInstance(applicationContext).draftDao()
        val queued = dao.getQueued()
        if (queued.isEmpty()) return Result.success()

        val api = ApiClient.getApi(applicationContext)
        var anyTransientFailure = false

        for (item in queued) {
            try {
                val filePart = item.attachmentUri?.takeIf { it.isNotBlank() }?.let { raw ->
                    FileUploadHelper.uriToMultipartPart(applicationContext, Uri.parse(raw), "image")
                }
                val res = api.createComplaint(
                    department = FileUploadHelper.textPart(item.departmentId.toString()),
                    category = item.categoryId?.let { FileUploadHelper.textPart(it.toString()) },
                    subcategory = item.subcategoryId?.let { FileUploadHelper.textPart(it.toString()) },
                    title = FileUploadHelper.textPart(item.title),
                    location = FileUploadHelper.textPart(item.location),
                    district = item.district.takeIf { it.isNotBlank() }?.let { FileUploadHelper.textPart(it) },
                    taluk = item.taluk.takeIf { it.isNotBlank() }?.let { FileUploadHelper.textPart(it) },
                    villageTown = item.villageTown.takeIf { it.isNotBlank() }?.let { FileUploadHelper.textPart(it) },
                    latitude = item.latitude?.let { FileUploadHelper.textPart(it.toString()) },
                    longitude = item.longitude?.let { FileUploadHelper.textPart(it.toString()) },
                    contactPhone = item.contactPhone.takeIf { it.isNotBlank() }?.let { FileUploadHelper.textPart(it) },
                    description = FileUploadHelper.textPart(item.description),
                    priority = FileUploadHelper.textPart(item.priority),
                    clientUuid = FileUploadHelper.textPart(item.clientUuid),
                    image = filePart
                )

                if (res.isSuccessful && res.body() != null) {
                    val code = res.body()!!.complaint.complaintId
                    dao.deleteById(item.localId)
                    NotificationHelper.showAlert(
                        applicationContext,
                        "Offline Grievance Synced",
                        "Queued complaint '${item.title}' submitted as #$code.",
                        code
                    )
                } else if (res.code() >= 500 || res.code() == 408 || res.code() == 429) {
                    // Render cold start or temporary server busy — retry cleanly when server is ready
                    anyTransientFailure = true
                } else {
                    val msg = ApiErrorParser.parse(res.errorBody()?.string(), "Sync rejected (${res.code()})")
                    dao.updateSyncState(item.localId, "ERROR", msg)
                }
            } catch (_: Exception) {
                anyTransientFailure = true
            }
        }

        return if (anyTransientFailure) Result.retry() else Result.success()
    }

    companion object {
        private const val UNIQUE_WORK_NAME = "civicconnect_offline_sync"

        fun enqueue(context: Context) {
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
            val req = OneTimeWorkRequestBuilder<OfflineSyncWorker>()
                .setConstraints(constraints)
                .build()
            WorkManager.getInstance(context.applicationContext)
                .enqueueUniqueWork(UNIQUE_WORK_NAME, ExistingWorkPolicy.REPLACE, req)
        }
    }
}
