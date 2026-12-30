use leptos::prelude::*;
use leptos_meta::{MetaTags, Stylesheet, Title, provide_meta_context};
use leptos_router::{
    StaticSegment,
    components::{Route, Router, Routes},
};

use crate::model::Health;

// Framework-agnostic: leptos_axum/leptos_actix both accept this as their
// shell closure, so only main.rs varies with backend_framework.
pub fn shell(options: LeptosOptions) -> impl IntoView {
    view! {
        <!DOCTYPE html>
        <html lang="en">
            <head>
                <meta charset="utf-8"/>
                <meta name="viewport" content="width=device-width, initial-scale=1"/>
                <AutoReload options=options.clone()/>
                <HydrationScripts options/>
                <MetaTags/>
            </head>
            <body>
                <App/>
            </body>
        </html>
    }
}

#[component]
pub fn App() -> impl IntoView {
    provide_meta_context();

    view! {
        <Stylesheet id="leptos" href="/pkg/devkit-app.css"/>
        <Title text="devkit Leptos"/>
        <Router>
            <main>
                <Routes fallback=|| "Page not found.".into_view()>
                    <Route path=StaticSegment("") view=HomePage/>
                </Routes>
            </main>
        </Router>
    }
}

#[component]
fn HomePage() -> impl IntoView {
    let health = Resource::new(|| (), |_| get_health());

    view! {
        <h1>"devkit Leptos"</h1>
        <p role="status">
            "API: "
            <Suspense fallback=|| "loading">
                {move || {
                    health
                        .get()
                        .map(|result| match result {
                            Ok(body) if body.db => "ok".to_string(),
                            _ => "unavailable".to_string(),
                        })
                }}
            </Suspense>
        </p>
    }
}

/// Isomorphic: called directly on the server during SSR, and over the network
/// after hydration. The real implementation lives in `server::db` and is
/// compiled only with the `ssr` feature; the client build gets a stub that
/// performs the HTTP call instead, so `Health` alone must compile for wasm too.
#[server]
pub async fn get_health() -> Result<Health, ServerFnError> {
    use crate::server::db;
    Ok(db::health(db::pool()).await)
}
