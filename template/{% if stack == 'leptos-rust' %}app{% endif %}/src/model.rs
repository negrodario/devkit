use serde::{Deserialize, Serialize};

/// Compiled for both the server and the wasm client: the `#[server]` function
/// in `app.rs` round-trips this type over the network after hydration.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Health {
    pub status: String,
    pub db: bool,
}
