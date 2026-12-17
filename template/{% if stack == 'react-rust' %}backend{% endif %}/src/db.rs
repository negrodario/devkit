use std::time::Duration;

use serde::Serialize;
use sqlx::{PgPool, postgres::PgPoolOptions};
use utoipa::ToSchema;

use crate::{config, error::AppError};

#[derive(Debug, Serialize, ToSchema)]
pub struct Health {
    pub status: &'static str,
    pub db: bool,
}

pub async fn connect() -> Result<PgPool, AppError> {
    let pool = PgPoolOptions::new()
        .max_connections(5)
        .acquire_timeout(Duration::from_secs(3))
        .connect(&config::database_url()?)
        .await?;
    sqlx::migrate!().run(&pool).await?;
    Ok(pool)
}

pub async fn health(pool: &PgPool) -> Health {
    let db = sqlx::query!(r#"SELECT 1 AS "value!""#)
        .fetch_one(pool)
        .await
        .is_ok_and(|row| row.value == 1);
    Health {
        status: if db { "ok" } else { "unavailable" },
        db,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn migrated_database_and_health() {
        let pool = connect().await.expect("test database and migrations");
        assert!(health(&pool).await.db);
        let row = sqlx::query!("SELECT value FROM devkit_probe WHERE id = 1")
            .fetch_one(&pool)
            .await
            .expect("committed migration");
        assert_eq!(row.value, 42);
    }

    #[tokio::test]
    async fn closed_pool_is_unhealthy_without_leaking_details() {
        let pool = PgPoolOptions::new()
            .connect_lazy("postgresql://unused:private@localhost/unused")
            .unwrap();
        pool.close().await;
        let body = serde_json::to_value(health(&pool).await).unwrap();
        assert_eq!(
            body,
            serde_json::json!({"status": "unavailable", "db": false})
        );
    }
}
