// Layanan Scala sederhana.
package com.demo

import scala.concurrent.Future

/** Repositori pengguna. */
trait UserRepo {
  def find(id: Int): Future[Option[String]]
}

object Main extends App {
  val name: String = "demo"
  private def helper(x: Int)(y: Int): Int = x + y
}
