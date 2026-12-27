use axum::{Json, extract::State, http::StatusCode};
use serde::Serialize;
use sqlx::PgPool;

#[derive(Debug, Serialize)]
pub struct Health {
    status: &'static str,
}

/// Reports whether the server can reach its database.
pub async fn health(State(pool): State<PgPool>) -> (StatusCode, Json<Health>) {
    match sqlx::query("SELECT 1").execute(&pool).await {
        Ok(_) => (StatusCode::OK, Json(Health { status: "healthy" })),
        Err(error) => {
            tracing::error!(%error, "health check failed");

            let body = Health { status: "no_database_connection" };
            (StatusCode::SERVICE_UNAVAILABLE, Json(body))
        }
    }
}
