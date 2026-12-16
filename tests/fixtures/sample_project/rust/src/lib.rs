//! Layanan todo berbasis axum.
use axum::{routing::get, Router};
use serde::Serialize;

/// Batas maksimum item.
pub const MAX_ITEMS: usize = 100;

/// Satu item todo.
#[derive(Serialize)]
pub struct Todo {
    pub id: u32,
    title: String,
}

pub enum Status { Open, Done(u32) }

pub trait Repo {
    fn find(&self, id: u32) -> Option<Todo>;
}

impl Todo {
    /// Buat todo baru.
    pub fn new(id: u32, title: &str) -> Self {
        Todo { id, title: title.to_string() }
    }
    fn secret(&self) {}
}

pub fn app() -> Router {
    Router::new().route("/todos", get(list).post(create))
}

#[test]
fn it_works() {}
