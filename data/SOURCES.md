# Official Data Sources Registry — MASHeritage

This registry tracks the official public documents and portals ingested for the MASHeritage bilingual RAG assistant. All sources have been verified for accessibility, content integrity, and licensing terms.

| # | ID | Title | Publisher | URL | Language | Site / Scope | Doc Type | Terms / License Note |
|---|---|---|---|---|---|---|---|---|
| 1 | `UNESCO_MY` | Malaysia World Heritage properties | UNESCO World Heritage Centre | https://whc.unesco.org/en/statesparties/my/ | EN | Malaysia Overview | HTML | Public page; attribute UNESCO |
| 2 | `UNESCO_1223` | Melaka and George Town, Historic Cities of the Straits of Malacca | UNESCO World Heritage Centre | https://whc.unesco.org/en/list/1223/ | EN | Melaka and George Town | HTML | UNESCO description CC-BY-SA IGO 3.0 |
| 3 | `UNESCO_1012` | Kinabalu Park | UNESCO World Heritage Centre | https://whc.unesco.org/en/list/1012/ | EN | Kinabalu Park, Sabah | HTML | UNESCO description CC-BY-SA IGO 3.0 |
| 4 | `UNESCO_1013` | Gunung Mulu National Park | UNESCO World Heritage Centre | https://whc.unesco.org/en/list/1013/ | EN | Gunung Mulu, Sarawak | HTML | UNESCO description CC-BY-SA IGO 3.0 |
| 5 | `UNESCO_1396` | Archaeological Heritage of the Lenggong Valley | UNESCO World Heritage Centre | https://whc.unesco.org/en/list/1396/ | EN | Lenggong Valley, Perak | HTML | UNESCO description CC-BY-SA IGO 3.0 |
| 6 | `UNESCO_1014` | The Archaeological Heritage of Niah National Park’s Caves Complex | UNESCO World Heritage Centre | https://whc.unesco.org/en/list/1014/ | EN | Niah National Park, Sarawak | HTML | UNESCO description CC-BY-SA IGO 3.0 |
| 7 | `UNESCO_1734` | FRIM Forest Park Selangor | UNESCO World Heritage Centre | https://whc.unesco.org/en/list/1734/ | EN | FRIM Forest Park Selangor | HTML | UNESCO description CC-BY-SA IGO 3.0 |
| 8 | `JWN_REGISTER_MS` | Tapak Warisan – National Heritage Register (Malay) | Jabatan Warisan Negara | https://www.heritage.gov.my/ms/tapak-warisan | MS | Malaysia National Sites | HTML | Official public portal; informational use |
| 9 | `JWN_REGISTER_EN` | Heritage Sites – National Heritage Register (English) | Jabatan Warisan Negara | https://www.heritage.gov.my/en/tapak-warisan | EN | Malaysia National Sites | HTML | Official public portal; informational use |
| 10 | `JWN_ACT_MS` | Dasar dan Perundangan – Akta Warisan Kebangsaan 2005 (Malay) | Jabatan Warisan Negara | https://www.heritage.gov.my/ms/info-jwn/dasar-perundangan.html | MS | National Heritage Act | HTML | Official public policy & definitions |
| 11 | `JWN_ACT_EN` | Policy and Legislation – National Heritage Act 2005 (English) | Jabatan Warisan Negara | https://www.heritage.gov.my/en/jwn-info/policy-and-legislation.html | EN | National Heritage Act | HTML | Official public policy & definitions |
| 12 | `MOTAC_CULTURE_STATS` | Buku Data Sektor Kebudayaan 2022–2024 | MOTAC Malaysia | https://www.motac.gov.my/wp-content/uploads/2026/04/Buku-Data-Sektor-Kebudayaan-2022-2024.pdf | MS | Malaysia Cultural Sector | PDF | Official public statistical publication |

> **Corpus v2 Update (Dec 2026):** `MOTAC_CULTURE_STATS` (68 pages, SHA-256 `0dbbc0b74f389e76...`) has been extracted, cleaned, and chunked into **188 Bahasa Malaysia chunks** in `data/prepared_chunks_clean_v2.jsonl` (`data/corpus_v2_manifest.json`), expanding the corpus from **1.6% MS (3/189)** to **53.9% MS (188/349)** (with 28 v1 defects removed: 9 Arabic, 4 CJK, 6 nav boilerplate, 9 short fragments) while keeping Topic 3–6 v1 files intact for audit continuity. *(Rows 8–11 JWN HTML portal pages contained navigation-only boilerplate and were excluded from v2; full-text Akta 645 PDF remains a future enhancement.)*
