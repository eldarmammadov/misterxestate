import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { readFileSync, readdirSync } from "node:fs";
import worker from "../dist/server/index.js";

const origin = "https://mister-x-estate.generousbetta2.chatgpt.site";
function database() {
  const db = new DatabaseSync(":memory:");
  for (const file of readdirSync("drizzle").filter(f => f.endsWith(".sql")).sort()) {
    db.exec(readFileSync("drizzle/" + file, "utf8"));
  }
  const DB = {prepare(sql) {
    const statement = db.prepare(sql);
    return {bind(...values) { return {
      first: () => statement.get(...values),
      run: () => ({meta:statement.run(...values)}),
      all: () => ({results:statement.all(...values)})
    }; }};
  }};
  return {db, DB};
}
test("members own their profile and subscription; email comes from the hosted identity", async () => {
  const {db, DB} = database();
  const path = origin + "/api/member";
  const member = (id, body, site=origin) => worker.fetch(new Request(path, {
    method:body ? "POST" : "GET",
    headers:{...id && {"oai-authenticated-user-id":id,"oai-authenticated-user-email":id+"@example.org"},
      ...body && {"Content-Type":"application/json", Origin:site}},
    body:body && JSON.stringify(body)
  }), {DB});
  assert.deepEqual(await (await member(null)).json(), {signedIn:false});
  const details = {name:"First Member", subscribed:true, email:"ignored@example.org",user_id:"other"};
  assert.equal((await member(null,details)).status,401);
  assert.equal((await member("a",details,"https://example.org")).status,403);
  assert.equal((await member("a",{name:"   ",subscribed:false})).status,422);
  assert.equal((await member("a")).headers.get("cache-control"),"no-store");
  assert.equal((await (await member("a",details)).json()).email,"a@example.org");
  assert.equal((await (await member("b")).json()).registered,false);
  assert.equal((await (await member("a")).json()).subscribed,true);
  await member("a",{name:"Edited",subscribed:false});
  assert.equal((await (await member("a")).json()).subscribed,false);
  assert.equal(db.prepare("SELECT count(*) c FROM member_profiles").get().c,1);
  db.close();
});
test("new services save distinct callbacks and requested arrival dates", async () => {
  const {db, DB} = database();
  const send = (service,arrivalDate) => worker.fetch(new Request(origin+"/api/callback-requests",{
    method:"POST",headers:{Origin:origin,"Content-Type":"application/json"},
    body:JSON.stringify({service,arrivalDate, phone:"+994500000000"})
  }),{DB});
  assert.equal((await send("homecoming","2027-02-30")).status,422);
  assert.equal((await send("homecoming","2027-02-28")).status,201);
  assert.equal((await send("homecoming","2027-02-28")).status,201);
  assert.equal((await send("homecoming","2027-03-01")).status,201);
  assert.equal((await send("move_in")).status,201);
  const rows = db.prepare("SELECT service_detail, arrival_date FROM callback_requests ORDER BY id").all();
  assert.deepEqual(rows.map(r=>[r.service_detail,r.arrival_date]),[
    ["homecoming","2027-02-28"],["homecoming","2027-03-01"],["move_in",null]
  ]);
  db.close();
});
