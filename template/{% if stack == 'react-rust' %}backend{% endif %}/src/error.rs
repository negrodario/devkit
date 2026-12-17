use thiserror::Error;

#[derive(Debug, Error)]
pub enum AppError {
    #[error("database configuration is missing")]
    Configuration,
    #[error("database connection failed")]
    Database(#[from] sqlx::Error),
    #[error("database migration failed")]
    Migration(#[from] sqlx::migrate::MigrateError),
    #[error("server failed")]
    Server(#[from] std::io::Error),
}
