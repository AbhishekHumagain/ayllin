package com.ayllin.companion

import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException

/** Safe, actionable failures without echoing server bodies, credentials, or private replies. */
internal class ApiFailure(message: String) : RuntimeException(message)

internal object ConnectionErrors {
    fun check(code: Int, speech: Boolean = false) {
        if (code == 200) return
        throw ApiFailure(when {
            code == 401 -> "Sign-in failed. Enter the cloud workspace password used on the website, not the old Mac password."
            code == 403 -> "The server rejected this request. Check the API deployment configuration."
            code in 300..399 -> "The server redirected this request. Use the HTTPS API address in Settings."
            speech && code == 503 -> "Server voice is not ready. Text works; finish the voice installation on Hostinger."
            code == 429 -> "The server is busy. Wait a moment and try again."
            code == 404 -> "This API endpoint is missing. Check the server address and deploy the current backend."
            code in 500..599 -> "The server is temporarily unavailable (HTTP $code). Try again shortly."
            else -> "The server rejected the request (HTTP $code)."
        })
    }

    fun describe(error: Exception): String = when (error) {
        is ApiFailure -> error.message ?: "Request failed."
        is UnknownHostException -> "The phone cannot resolve the API address. Check Wi-Fi, mobile data, and Private DNS."
        is SSLException -> "HTTPS certificate verification failed. Check the phone date and the server certificate."
        is SocketTimeoutException -> "The API request timed out. Check the phone connection and try again."
        is ConnectException -> "The phone could not connect to the API. Check Wi-Fi or mobile data."
        else -> "The server returned an unexpected response. Try again or check the deployment."
    }
}
