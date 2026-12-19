// NOT BUILT LOCALLY (see settings.gradle.kts)
package com.example.fieldservice.app.sync

import com.example.fieldservice.core.model.Job
import com.example.fieldservice.core.model.JobStatus
import com.example.fieldservice.core.model.JobType
import com.example.fieldservice.core.model.LatLng
import com.example.fieldservice.core.model.ProofOfDelivery
import com.example.fieldservice.core.sync.Change
import com.example.fieldservice.core.sync.Conflict
import com.example.fieldservice.core.sync.ConflictKind
import com.example.fieldservice.core.sync.PushResult
import com.example.fieldservice.core.sync.SyncApi
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * JSON over HTTPS to the dispatch backend:
 *   POST {base}sync/push  [changes]            -> [{opId, duplicate, job, conflict?}]
 *   POST {base}sync/pull  {driver, versions}   -> [jobs]
 * The backend is expected to apply changes with the same rules as
 * core's ConflictResolver (InMemoryServer is the reference implementation).
 * No backend exists in this repository; the URL comes from local.properties.
 */
class HttpSyncApi(private val baseUrl: String, private val token: () -> String) : SyncApi {

    override fun push(changes: List<Change>): List<PushResult> {
        val body = JSONArray(changes.map { c ->
            JSONObject().put("opId", c.opId).put("jobId", c.jobId).put("baseVersion", c.baseVersion)
                .put("at", c.at).put("by", c.by).put("status", c.status?.name)
                .put("noteAppend", c.noteAppend).put("failureReason", c.failureReason)
                .put("proof", c.proof?.let { JSONObject().put("receivedBy", it.receivedBy).put("photoCount", it.photoCount) })
        })
        val reply = JSONArray(post("sync/push", body.toString()))
        return (0 until reply.length()).map { i ->
            val o = reply.getJSONObject(i)
            PushResult(
                opId = o.getString("opId"),
                job = job(o.getJSONObject("job")),
                conflict = o.optJSONObject("conflict")?.let {
                    Conflict(it.getString("jobId"), it.getString("opId"), ConflictKind.valueOf(it.getString("kind")), it.optString("detail"))
                },
                duplicate = o.optBoolean("duplicate"),
            )
        }
    }

    override fun pull(assignedTo: String, sinceVersion: Map<String, Int>): List<Job> {
        val body = JSONObject().put("driver", assignedTo).put("versions", JSONObject(sinceVersion as Map<*, *>))
        val reply = JSONArray(post("sync/pull", body.toString()))
        return (0 until reply.length()).map { job(reply.getJSONObject(it)) }
    }

    private fun post(path: String, json: String): String {
        val conn = URL(baseUrl + path).openConnection() as HttpURLConnection
        try {
            conn.requestMethod = "POST"
            conn.connectTimeout = 10_000
            conn.readTimeout = 20_000
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json")
            conn.setRequestProperty("Authorization", "Bearer ${token()}")
            conn.outputStream.use { it.write(json.toByteArray()) }
            if (conn.responseCode !in 200..299) throw IOException("sync failed: HTTP ${conn.responseCode}")
            return conn.inputStream.bufferedReader().readText()
        } finally {
            conn.disconnect()
        }
    }

    private fun job(o: JSONObject) = Job(
        id = o.getString("id"),
        type = JobType.valueOf(o.getString("type")),
        customer = o.getString("customer"),
        address = o.getString("address"),
        location = LatLng(o.getDouble("lat"), o.getDouble("lng")),
        windowStart = o.getLong("windowStart"),
        windowEnd = o.getLong("windowEnd"),
        serviceMinutes = o.optInt("serviceMinutes", 10),
        status = JobStatus.valueOf(o.getString("status")),
        assignedTo = o.getString("assignedTo"),
        notes = o.optString("notes"),
        failureReason = o.optString("failureReason").ifEmpty { null },
        proof = o.optJSONObject("proof")?.let { ProofOfDelivery(it.getString("receivedBy"), it.optInt("photoCount")) },
        version = o.getInt("version"),
        updatedAt = o.getLong("updatedAt"),
        updatedBy = o.optString("updatedBy"),
    )
}
