mod db;

use actix_web::{get, web, App, HttpServer, Responder};
use crate::db::Database;

/// Lists items.
#[get("/items")]
async fn list_items(data: web::Data<Database>) -> impl Responder {
    web::Json(data.all())
}

pub struct Config {
    pub port: u16,
}

impl Config {
    pub fn from_env() -> Self {
        let port = std::env::var("PORT").unwrap_or_default().parse().unwrap_or(8080);
        Config { port }
    }
}

#[actix_web::main]
async fn main() -> std::io::Result<()> {
    let config = Config::from_env();
    let db = Database::new();
    HttpServer::new(move || App::new().app_data(web::Data::new(db.clone())).service(list_items))
        .bind(("0.0.0.0", config.port))?
        .run()
        .await
}
