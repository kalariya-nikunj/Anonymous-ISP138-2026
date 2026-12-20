// Loaded by the Vercel build only. Local workspaces use their own loopback session.
window.zavixCloud = (() => {
  let client, owner;
  const login = () => location.replace("/#/login");
  async function start() {
    const response = await fetch("/api/config", { cache: "no-store" });
    const cfg = await response.json();
    if (!response.ok || !cfg.login_configured) throw new Error("Sign-in is temporarily unavailable.");
    client = window.supabase.createClient(cfg.supabase_url, cfg.supabase_anon_key);
    const { data: { session } } = await client.auth.getSession();
    if (!session) return login();
    owner = session.user.id;
    client.auth.onAuthStateChange((event, next) => {
      if (event === "SIGNED_OUT" || next?.user.id !== owner) location.replace("/#/login");
    });
    window.addEventListener("pageshow", e => { if (e.persisted) location.reload(); });
    const profile = document.getElementById("profileChip");
    profile.title = "Account";
    profile.role = "button";
    profile.tabIndex = 0;
    profile.setAttribute("aria-label", "Account options");
    profile.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        profile.click();
      }
    });
    profile.addEventListener("click", () => {
      const signOut = h("button", { class: "glass-btn secondary", onclick: async () => {
        signOut.disabled = true;
        const { error } = await client.auth.signOut({ scope: "local" });
        if (error) { signOut.disabled = false; toast(error.message); }
      } }, "Sign out");
      openModal("Account", h("div", { class: "card" }, h("p", {}, session.user.email),
        h("div", { class: "btns" }, h("a", { class: "glass-btn", href: "/#/" }, "Overview"), signOut)));
    });
    const metadata = session.user.user_metadata || {};
    const name = [metadata.full_name, metadata.name, metadata.display_name]
      .find(value => typeof value === "string" && value.trim());
    return name?.trim() || session.user.email?.split("@")[0] || "Account";
  }

  async function request(path, options = {}) {
    if (!path.startsWith("/api/")) throw new Error("Invalid workspace address.");
    const { data: { session } } = await client.auth.getSession();
    if (!session || session.user.id !== owner) {
      login();
      throw new Error("Please sign in again.");
    }
    const headers = new Headers(options.headers);
    headers.delete("X-Zavix-Token");
    headers.set("Authorization", "Bearer " + session.access_token);
    if (path === "/api/lab/upload" && new Blob([options.body]).size > 4000000) {
      const compressed = new Blob([options.body]).stream().pipeThrough(new CompressionStream("gzip"));
      options.body = await new Response(compressed).blob();
      if (options.body.size > 4000000) throw new Error("This file exceeds 4 MB compressed. Choose a smaller dataset.");
      headers.set("X-Zavix-Compression", "gzip");
    }
    const result = await fetch(path, { ...options, headers, cache: "no-store", redirect: "error" });
    if (result.status === 401) {
      await client.auth.signOut({ scope: "local" });
      login();
    }
    if (!result.headers.get("content-type")?.includes("application/json")) {
      throw new Error("The workspace could not load this request. Please try again.");
    }
    return result;
  }
  return { start, request };
})();
