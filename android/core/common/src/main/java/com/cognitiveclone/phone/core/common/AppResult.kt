package com.cognitiveclone.phone.core.common

/**
 * A minimal success/failure wrapper for use-case and repository return
 * types. Named `AppResult` (not `Result`) to avoid clashing with
 * `kotlin.Result`, which is unsuitable here because we want a sealed type
 * with a named, catchable [Failure] payload rather than boxed exceptions.
 */
sealed class AppResult<out T> {
    data class Success<out T>(val value: T) : AppResult<T>()
    data class Failure(val error: AppError) : AppResult<Nothing>()

    inline fun <R> map(transform: (T) -> R): AppResult<R> = when (this) {
        is Success -> Success(transform(value))
        is Failure -> this
    }

    inline fun onSuccess(action: (T) -> Unit): AppResult<T> {
        if (this is Success) action(value)
        return this
    }

    inline fun onFailure(action: (AppError) -> Unit): AppResult<T> {
        if (this is Failure) action(error)
        return this
    }

    fun getOrNull(): T? = (this as? Success)?.value

    companion object {
        fun <T> success(value: T): AppResult<T> = Success(value)
        fun failure(error: AppError): AppResult<Nothing> = Failure(error)
    }
}

/** Non-exception-based error taxonomy so callers can branch without `catch`. */
sealed class AppError(open val message: String) {
    data class Network(override val message: String) : AppError(message)
    data class Protocol(override val message: String) : AppError(message)
    data class NotRegistered(override val message: String = "Device is not registered") : AppError(message)
    data class Unexpected(override val message: String, val cause: Throwable? = null) : AppError(message)
}
