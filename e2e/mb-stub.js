// Servidor falso do MusicBrainz + Cover Art Archive só para os testes E2E (sem internet).
const http = require("node:http");

const REL = "11111111-2222-3333-4444-555555555555";
const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(64, 1)]);
const recordings = {
  recordings: [
    {
      id: "rec-1", score: 100, title: "Halo (MB)", length: 200000,
      "artist-credit": [{ name: "Artista MB", joinphrase: "" }],
      tags: [{ name: "synthpop", count: 3 }],
      releases: [{ id: REL, title: "Álbum MB", status: "Official", date: "2012-06-01", media: [{ track: [{ number: "7" }] }] }],
    },
  ],
};

http
  .createServer((req, res) => {
    if (req.url.startsWith("/ws/2/recording")) {
      res.setHeader("Content-Type", "application/json");
      return res.end(JSON.stringify(recordings));
    }
    if (req.url.startsWith(`/cover/release/${REL}/front-500`)) {
      res.setHeader("Content-Type", "image/png");
      return res.end(PNG);
    }
    if (req.url.startsWith("/lrclib/get")) {
      res.setHeader("Content-Type", "application/json");
      return res.end(JSON.stringify({ id: 1, instrumental: false, plainLyrics: "Verso de teste\nSegundo verso", syncedLyrics: "[00:01.00] Verso de teste\n[00:03.00] Segundo verso" }));
    }
    res.statusCode = 404;
    res.end();
  })
  .listen(Number(process.argv[2]), "127.0.0.1");
