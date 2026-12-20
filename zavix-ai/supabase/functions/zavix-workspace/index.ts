// Server-to-server workspace access. The project-wide Data API stays disabled.
import postgres from "npm:postgres@3.4.7"

const db = postgres(Deno.env.get("SUPABASE_DB_URL")!, {
  prepare: false, max: 1, idle_timeout: 10, connect_timeout: 8,
})
const reply = (status: number, data: object = {}) =>
  Response.json(data, { status, headers: { "Cache-Control": "private, no-store" } })

Deno.serve(async (request) => {
  const write = request.method === "POST"
  if (!write && request.method !== "GET") return reply(405)
  const authorization = request.headers.get("authorization") ?? ""
  if (!authorization.startsWith("Bearer ")) return reply(401)
  try {
    const auth = await fetch(Deno.env.get("SUPABASE_URL") + "/auth/v1/user", {
      headers: { authorization, apikey: request.headers.get("apikey") || Deno.env.get("SUPABASE_ANON_KEY")! },
      redirect: "error", signal: AbortSignal.timeout(8000),
    })
    if (!auth.ok) return reply([401, 403].includes(auth.status) ? 401 : 503)
    const { id } = await auth.json()
    if (typeof id !== "string" || !/^[a-f0-9-]{36}$/i.test(id)) return reply(401)

    let expected: string | null = null
    let payload = ""
    if (write) {
      if (Number(request.headers.get("content-length")) > 16842752) return reply(413)
      const input = await request.json().catch(() => null)
      const data = input?.payload
      if (data?.version !== 1 || typeof data.snapshot !== "string" ||
          data.snapshot.length > 16777216 || typeof data.signature !== "string" ||
          !/^[a-f0-9]{64}$/.test(data.signature)) return reply(400)
      expected = input.expected
      if (expected !== null && (typeof expected !== "string" || expected.length > 48)) return reply(400)
      payload = JSON.stringify({ version: 1, signature: data.signature, snapshot: data.snapshot })
    }

    const row = await db.begin(async (sql) => {
      // Apply the existing owner policy, including on first save. Never take the ID from the body.
      await sql`set local role authenticated`
      await sql`select set_config('request.jwt.claim.sub', ${id}, true)`
      if (!write) {
        const [state] = await sql`select payload, updated_at::text as updated_at
          from public.zavix_user_state where user_id = ${id}::uuid`
        return state ?? null
      }
      if (expected === null) {
        const [created] = await sql`insert into public.zavix_user_state (user_id, payload)
          values (${id}::uuid, ${payload}::jsonb) on conflict (user_id) do nothing returning user_id`
        return created ?? null
      }
      const [saved] = await sql`update public.zavix_user_state
        set payload = ${payload}::jsonb, updated_at = clock_timestamp()
        where user_id = ${id}::uuid and updated_at = ${expected}::timestamptz returning user_id`
      return saved ?? null
    })
    if (write && !row) return reply(409)
    return reply(200, { user_id: id, row })
  } catch (error) {
    console.error("Workspace unavailable", error instanceof Error ? error.name : "Error")
    return reply(503)
  }
})
