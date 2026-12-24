import dotenv from "dotenv";
import { Files } from "files-sdk";
import { neon } from "files-sdk/neon";

// Load branch env vars from .env.local (never logged).
dotenv.config({ path: ".env.local" });

const files = new Files({
  adapter: neon({
    bucket: "uploads",
  }),
});

const key = "smoke-test/hello-runwayx.txt";
const payload = `Hello from RUNWAY X on Neon Object Storage!\nUploaded at: ${new Date().toISOString()}\nBucket: uploads\n`;

const uploaded = await files.upload(key, payload, {
  contentType: "text/plain; charset=utf-8",
});
console.log("UPLOADED:", { key: uploaded.key, size: uploaded.size, etag: uploaded.etag });

const listed = await files.list({ prefix: "smoke-test/" });
console.log("LIST:", listed.files ?? listed.items ?? listed);

const downloaded = await files.download(key);
const content = await downloaded.text();
console.log("READ_BACK_CONTENT:\n" + content);
