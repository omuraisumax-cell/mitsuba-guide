// Fixed fictional cases computed with the published Python rules.
'use strict';
const FIXTURES = Object.freeze({
  "medical/2024/200000": [
    100000,
    200000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "medical/2024/250000": [
    120000,
    220000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "medical/2024/150000": [
    0,
    100000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "salary/2024/1500000": [
    950000,
    550000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2024/pdf/001.pdf#page=11"
  ],
  "salary/2024/2500000": [
    1670000,
    830000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2024/pdf/001.pdf#page=11"
  ],
  "salary/2024/3800000": [
    2600000,
    1200000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2024/pdf/001.pdf#page=11"
  ],
  "medical/2025/200000": [
    100000,
    200000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "medical/2025/250000": [
    120000,
    220000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "medical/2025/150000": [
    0,
    100000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "salary/2025/1500000": [
    850000,
    650000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2025/pdf/001.pdf#page=11"
  ],
  "salary/2025/2500000": [
    1670000,
    830000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2025/pdf/001.pdf#page=11"
  ],
  "salary/2025/3800000": [
    2600000,
    1200000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2025/pdf/001.pdf#page=11"
  ],
  "medical/2026/200000": [
    100000,
    200000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "medical/2026/250000": [
    120000,
    220000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "medical/2026/150000": [
    0,
    100000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm"
  ],
  "salary/2026/1500000": [
    760000,
    740000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/publication/pamph/gensen/nencho2026/pdf/205.pdf#page=1"
  ],
  "salary/2026/2500000": [
    1670000,
    830000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/publication/pamph/gensen/nencho2026/pdf/205.pdf#page=1"
  ],
  "salary/2026/3800000": [
    2600000,
    1200000,
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm",
    "https://www.nta.go.jp/publication/pamph/gensen/nencho2026/pdf/205.pdf#page=1"
  ]
});
