use std::env;

use crate::server::error::AppError;

pub fn database_url() -> Result<String, AppError> {
    // Host direnv loads the host URL; containers explicitly select pod-local DB.
    let key = if env::var("DEVKIT_CONTAINER").as_deref() == Ok("1") {
        "DATABASE_URL_CONTAINER"
    } else {
        "DATABASE_URL"
    };
    env::var(key).map_err(|_| AppError::Configuration)
}

pub fn init_tracing() {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env().unwrap_or_else(|_| "info".into()),
        )
        .init();
}
