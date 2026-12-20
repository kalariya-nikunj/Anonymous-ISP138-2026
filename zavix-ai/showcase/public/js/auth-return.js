// Forward OAuth and email callbacks before the public scene can start.
if (location.pathname === "/" &&
    (new URLSearchParams(location.search).has("code") ||
     /(?:^#|&)access_token=/.test(location.hash) ||
     new URLSearchParams(location.search).has("error"))) {
  location.replace("/login.html" + location.search + location.hash);
}
