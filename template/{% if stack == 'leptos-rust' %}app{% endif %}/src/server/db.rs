use std::{sync::OnceLock, time::Duration};

use sqlx::{PgPool, postgres::PgPoolOptions};

use crate::{
    model::Health,
    server::{config, error::AppError},
};

// A single process-wide pool, set once at startup and read by both the
// `/health` route and the isomorphic `get_health` server function; it avoids
// threading framework-specific request context through either integration.
static POOL: OnceLock<PgPool> = OnceLock::new();

pub async fn connect() -> Result<PgPool, AppError> {
    let pool = PgPoolOptions::new()
        .max_connections(5)
        .acquire_timeout(Duration::from_secs(3))
        .connect(&config::database_url()?)
        .await?;
    sqlx::migrate!().run(&pool).await?;
    let _ = POOL.set(pool.clone());
    Ok(pool)
}

pub fn pool() -> &'static PgPool {
    POOL.get().expect("database pool initialized at startup")
}

pub async fn health(pool: &PgPool) -> Health {
    let db = sqlx::query!(r#"SELECT 1 AS "value!""#)
        .fetch_one(pool)
        .await
        .is_ok_and(|row| row.value == 1);
    Health {
        status: if db { "ok" } else { "unavailable" }.to_string(),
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
        let body = health(&pool).await;
        assert_eq!(
            body,
            Health {
                status: "unavailable".to_string(),
                db: false
            }
        );
    }
}
