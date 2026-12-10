# Classical dictionary witnesses

`make identity-fetch` reads both via the public Shamela MCP endpoint
`https://mcp.shamela.ws`. Each archive is a deterministic gzip of UTF-8 JSON
Lines, with one row per Shamela page ID. Each row records the book ID, page ID,
printed-page citation, body text and separately retrieved editorial footnotes.

| File | Edition | Shamela pages |
| --- | --- | ---: |
| `tahdhib_3722.jsonl.gz` | Al-Mizzī, *Tahdhīb al-kamāl fī asmāʾ al-rijāl*, ed. Bashshār ʿAwwād Maʿrūf, Muʾassasat al-Risāla, Beirut, 1st ed., 1400/1980. [Edition record](https://shamela.ws/book/3722/1) | 19,002 |
| `jarh_2170.jsonl.gz` | Ibn Abī Ḥātim, *al-Jarḥ wa-l-taʿdīl*, Dāʾirat al-Maʿārif al-ʿUthmāniyya, Hyderabad, 1st ed., and Dār Iḥyāʾ al-Turāth al-ʿArabī, Beirut. [Title page of the Taqdima](https://shamela.ws/book/2170/1) | 4,229 |

SHA-256 of the committed archives

- `tahdhib_3722.jsonl.gz` — `1f09a0182f98baddc74c6026dd6467cb252c7c9d81c3e5d52cd69904dd7d101c`
- `jarh_2170.jsonl.gz` — `f39929d9b6575be15e2aa755ce95230dda7ac448a93799b1b77955ae3e15be68`
