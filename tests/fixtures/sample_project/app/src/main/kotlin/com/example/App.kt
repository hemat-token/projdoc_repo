package com.example

import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path

/** Layanan API utama aplikasi. */
interface ApiService {
    @GET("users/{id}")
    suspend fun getUser(@Path("id") id: Int): User

    @POST("auth/login")
    suspend fun login(username: String, password: String): Token
}

data class User(val id: Int, val name: String)
data class Token(val value: String)

sealed class Screen(val route: String) {
    object Home : Screen("home")
    object Profile : Screen("profile/{id}")
}

const val BASE_URL = "https://api.example.org/v1/"

/** Titik masuk UI. */
fun AppNav(startDestination: String = "home") {
    NavHost(startDestination = "home") {
        composable("home") { }
        composable("profile/{id}") { }
    }
}

private fun helper(x: Int): Int = x + 1
