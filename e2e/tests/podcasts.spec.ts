import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { expect, test } from "@playwright/test";
import { openAndScan, seed } from "../support";

/** WAV mudo de 1 s (curto de propósito: o episódio termina sozinho e dispara o "ouvido"). */
function wav(): Buffer {
  const samples = 8000;
  const buf = Buffer.alloc(44 + samples * 2);
  buf.write("RIFF", 0);
  buf.writeUInt32LE(36 + samples * 2, 4);
  buf.write("WAVEfmt ", 8);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(8000, 24);
  buf.writeUInt32LE(16000, 28);
  buf.writeUInt16LE(2, 32);
  buf.writeUInt16LE(16, 34);
  buf.write("data", 36);
  buf.writeUInt32LE(samples * 2, 40);
  return buf;
}

let server: Server;
let base = "";

test.beforeAll(async () => {
  const audio = wav();
  server = createServer((req, res) => {
    if (req.url === "/feed.xml") {
      const item = (n: number, days: number) =>
        `<item><title>Episódio ${n}</title><guid>ep-${n}</guid><pubDate>${new Date(Date.now() - days * 864e5).toUTCString()}</pubDate>` +
        `<enclosure url="${base}/ep${n}.wav" type="audio/wav" length="${audio.length}"/></item>`;
      res.writeHead(200, { "content-type": "application/rss+xml" });
      res.end(`<?xml version="1.0"?><rss version="2.0"><channel><title>Papo E2E</title>${item(2, 1)}${item(1, 9)}</channel></rss>`);
    } else if (req.url?.endsWith(".wav")) {
      res.writeHead(200, { "content-type": "audio/wav", "content-length": audio.length });
      res.end(audio);
    } else {
      res.writeHead(200, { "content-type": "text/html" });
      res.end("<html><body>nada de feed aqui</body></html>");
    }
  });
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});

test.afterAll(() => server.close());

test("podcasts: cadastra, baixa só o último, baixa o outro sob demanda, marca como ouvido e remove", async ({ page }) => {
  await seed();
  await openAndScan(page);

  await page.getByRole("button", { name: "Podcasts", exact: true }).click();
  const section = page.getByRole("region", { name: "Podcasts" });
  await expect(section.getByText("Nenhum podcast ainda.")).toBeVisible();

  // um endereço que não é feed mostra o motivo
  await section.getByLabel("Endereço do feed (RSS)").fill(`${base}/pagina`);
  await section.getByRole("button", { name: "Adicionar" }).click();
  await expect(section.getByRole("alert")).toContainText("não parece um feed");

  await section.getByLabel("Endereço do feed (RSS)").fill(`${base}/feed.xml`);
  await section.getByRole("button", { name: "Adicionar" }).click();
  await expect(section.getByRole("heading", { name: "Papo E2E" })).toBeVisible();
  await expect(section.getByText("2 episódios · 1 baixado(s)")).toBeVisible();

  // a URL guarda a aba
  await expect(page).toHaveURL(/aba=podcasts/);

  // só o último foi baixado; o outro espera pedido
  const eps = section.getByRole("list", { name: "Episódios de Papo E2E" });
  await expect(eps.getByRole("button", { name: "Tocar episódio Episódio 2" })).toBeVisible();
  await eps.getByRole("button", { name: "Baixar episódio Episódio 1" }).click();
  await expect(eps.getByRole("button", { name: "Tocar episódio Episódio 1" })).toBeVisible({ timeout: 15_000 });
  await expect(section.getByText("2 baixado(s)")).toBeVisible();

  // os episódios não entram na biblioteca de músicas
  await page.getByRole("button", { name: "Biblioteca", exact: true }).click();
  await expect(page.getByText("6 resultado(s)")).toBeVisible();
  await page.getByRole("button", { name: "Podcasts", exact: true }).click();

  // tocar o mais antigo: as faixas são curtas, terminam sozinhas e o "ouvido" é marcado (a fila segue para o mais novo)
  await eps.getByRole("button", { name: "Tocar episódio Episódio 1" }).click();
  await expect(eps.getByText(/· ouvido/)).toHaveCount(2, { timeout: 20_000 });
  await expect(section.getByText(/não ouvido/)).toHaveCount(0);

  // desmarcar um deles
  await eps.getByRole("button", { name: "Marcar como não ouvido: Episódio 1" }).click();
  await expect(eps.getByText(/· ouvido/)).toHaveCount(1);
  await expect(section.getByText("1 não ouvido(s)")).toBeVisible();

  // remover apaga tudo
  page.once("dialog", (d) => d.accept());
  await section.getByRole("button", { name: "Remover Papo E2E" }).click();
  await expect(section.getByText("Nenhum podcast ainda.")).toBeVisible();
});
