import readline from "node:readline";
import { createOpencodeClient } from "/opt/opencode/node_modules/@opencode-ai/sdk/dist/v2/client.js";

const client = createOpencodeClient({ baseUrl: "http://127.0.0.1:4096" });
const subscriptions = new Map();
let nextSubscription = 1;

async function invoke(request) {
  const [resource, method] = request.operation.split(".");
  if (resource === "event" && method === "subscribe") {
    const result = await client.event.subscribe(request.parameters);
    const subscriptionID = `events-${nextSubscription++}`;
    subscriptions.set(subscriptionID, result.stream[Symbol.asyncIterator]());
    return { subscriptionID };
  }
  if (resource === "event" && method === "next") {
    const events = subscriptions.get(request.subscriptionID);
    if (!events) throw new Error("unknown event subscription");
    return events.next();
  }
  if (resource === "event" && method === "close") {
    const events = subscriptions.get(request.subscriptionID);
    subscriptions.delete(request.subscriptionID);
    await events?.return?.();
    return { closed: true };
  }
  const target = client[resource]?.[method];
  if (typeof target !== "function") throw new Error("unsupported OpenCode operation");
  return target.call(client[resource], request.parameters);
}

const input = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
input.on("line", async (line) => {
  let id = null;
  try {
    const message = JSON.parse(line);
    id = message.id;
    process.stdout.write(`${JSON.stringify({ id, result: await invoke(message.request) })}\n`);
  } catch (error) {
    process.stdout.write(`${JSON.stringify({ id, error: { name: error.name, message: error.message } })}\n`);
  }
});