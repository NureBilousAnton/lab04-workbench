use axum::{Json, extract::{Path, State}};
use sqlx::PgPool;

use crate::{errors::Error, models::User};

pub async fn find_users(
    State(pool): State<PgPool>,
    Path(name): Path<String>,
) -> Json<Vec<User>> {
    let query = format!("SELECT * FROM users WHERE username LIKE '%{name}%'");

    let users = sqlx::query_as::<_, User>(&query)
        .fetch_all(&pool)
        .await
        .unwrap();

    Json(users)
}

pub async fn delete_user(
    State(pool): State<PgPool>,
    Path(id): Path<i64>,
) -> Result<(), Error> {
    sqlx::query("DELETE FROM users WHERE id = $1")
        .bind(id)
        .execute(&pool)
        .await?;

    Ok(())
}
