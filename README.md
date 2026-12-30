# AIカルテ（ai-karute）v2

[Web版をコピーする](PROMPT.md) · [19秒のデモを見る](assets/demo-reel.mp4) · [English](#english)

**AIに何を任せて、どこで「やっぱり自分で決める」と言った？**

AIカルテは、あなたが書いた依頼や訂正、最終判断から、仕事が進む条件とつまずく条件を探します。手元で読み返す詳しい分析と、Xで見せたい要点を別々に作ります。

| 本人専用 | X公開専用 |
| --- | --- |
| **全7章の超詳細分析レポート** | **ゆったり19秒のショート動画キット** |
| A4 PDFと、ブラウザーで読めるHTML | MP4、公開用HTML、PNGカード5枚、一覧画像、投稿案 |
| 判断の背景、4つのつまずき、改善策、最初の30日 | 匿名化した要点。強み2件と急所2件を大判の2対2カードで紹介 |

[![架空のミナトさんの対AI MBTI、4軸、レーダー、強みと急所、来年の計画を示す公開カード5枚](assets/preview-grid.png)](assets/preview-grid.png)

[公開カードの一覧を拡大](assets/preview-grid.png) · [デモ動画を開く（MP4・19秒）](assets/demo-reel.mp4)

見本のミナトさんは架空の人物です。対AI MBTIは **CSAF・冷静な編集デスク**。数字が出てくると、いつ、誰が、どんな条件で測ったのかを確かめます。ところが、下書きでも同じ精度を求めると、追加の調査が続いて公開が遅れます。

本人用レポートでは、そこで試す行動まで決めます。例えば「調査の前に問いを一つ書く。45分で区切り、確認できなかった点を明記して構成づくりに移る」。公開カードには「調べすぎの公開遅れ」と短くまとめます。

## 使い方

### ChatGPT・Claude・Gemini のWeb版で作る

1. [PROMPT.md](PROMPT.md) の枠を丸ごとコピーして、普段使っているAIに貼ります。
2. 過去の会話が見えない場合は、最初の依頼、途中の訂正、最後に決めたことが分かる自分の発言を、個人名や機密を除いて渡します。
3. 本人用と公開用を分けて保存します。PDFや動画を直接作れるかどうかは、そのチャットの実行環境によります。

### エージェントにローカルの履歴から作ってもらう

スキルを読み込んでPython 3を実行できるエージェントで使います。次のコマンドでスキルを追加します。

```bash
npx skills add yebisu0529-ship-it/ai-karute --skill ai-karute
```

Claude Code では、次のコマンドでマーケットプレースを追加し、そこから `ai-karute` をインストールできます。

```text
/plugin marketplace add yebisu0529-ship-it/ai-karute
```

手動で入れる場合は[スキルのフォルダー](skills/ai-karute)を中身ごとエージェントのスキル置き場にコピーします。導入後は `/ai-karute` または「ai-karute を使ってAIカルテを作って」と伝えます。

```text
/ai-karute 2026年を振り返って。来年は試作品を人に見せるところまで進めたい。demo-a フォルダーは除外して。
```

期間の指定がなければ12月は今年、1月は昨年、それ以外は当月を含む直近12か月を振り返ります。[スキルの手順](skills/ai-karute/SKILL.md)で処理の流れを確認できます。

## 本人用の全7章で分かること

表紙の総評では、3つの職能が一つの仕事でどう組み合わさるかを読み解きます。

1. **AIとの組み方**　対AI MBTIの4軸と16タイプ、うまくいく頼み方、AIの3役と盲点
2. **頭の使い方と感情**　知能6領域のレーダー、EQの見立て、気分が上がる場面と消耗する場面
3. **性格と才能**　Big Fiveの同じ因子で傾向が分かれる条件、ユング4機能、エニアグラム、上位6資質と人間関係の相性
4. **2026年の軌跡**　転機、隠れたクセ、時刻情報がある場合の24時間・曜日別リズム
5. **つまずきの取扱説明書**　4つの因果ループ、伸びる環境、少ない手間で試せる習慣3つ
6. **2027年の勝負テーマ**　3つの賭け、最小実験、撤退基準、AIに任せることと自分が決めること
7. **最初の30日**　週ごとの成果物と確認方法、明日そのまま貼れる依頼文、分析の前提

IQ・EQや性格の見立ては、会話で観察できた行動に基づく参考情報です。標準化検査や医学・心理の専門診断ではありません。

## 保存先と必要な環境

スキル版で2026年を指定した場合の出力例です。**納品先の直下には本人用のレポートがあります。フォルダーごと共有しないでください。**

```text
ai-karute-2026-report.html
ai-karute-2026-report.pdf
public/
  ai-karute-2026-public.html
  ai-karute-2026-x.mp4
  cards/                  PNG 5枚
  preview-grid.png
  x-post.txt
```

| 作りたいもの | ローカルで直接出力するための環境 |
| --- | --- |
| HTML・投稿案 | Python 3 |
| A4 PDF | Chrome、Edge、Chromium のいずれか。自動検出できない場合は `AI_KARUTE_BROWSER` に実行ファイルを指定 |
| PNG・MP4 | Pillow、日本語フォント、動画にはFFmpeg（libx264対応）。フォントは `AI_KARUTE_FONT` でも指定可能 |

動画は **1080×1080、30fps、3.8秒×5シーン**。各シーンは冒頭0.45秒で文字や図が現れ、残り3.35秒は静止します。4枚目は強みと急所を2件ずつ並べます。

直接出力できなかった場合は、本人用HTMLを開いてA4で印刷・PDF保存できます。公開用HTMLでは動画やPNGの保存、投稿文のコピーができます。ブラウザーでの録画は MediaRecorder の対応状況によりMP4またはWebMになり、録画できない場合もあります。

## 履歴を渡す前と、Xに載せる前に

- 根拠は本人の言葉です。AIの回答・メモリ・貼付記事やコードは除き、AIへの短い作業指示だけで人柄を判断しません。
- スクリプトはローカルで実行し、認証ファイルやCookieには触れません。**エージェントが読む抜粋は通常のチャットと同じ条件でモデルに処理されます。** Web版への貼り付けや添付も同様です。
- 非公開の名称は自動判別できません。検出・抽出時に `--skip-projects` で対象を除外し、出力時に `--forbidden` で公開データと期間に残したくない語を指定してください。
- 本人用の `report` は `public/` に埋め込みません。公開用の `publicShare` に書いた内容はHTMLのソースからも読めます。投稿前に、匿名でも個人や仕事が分かる情報が残っていないか確認してください。自動投稿はしません。

[プライバシーと除外方法](skills/ai-karute/references/privacy.md) · [データ形式と文字数条件](skills/ai-karute/references/schema_and_types.md)

## 対AI MBTI 16タイプ早見表

AIとの組み方を4文字で表す独自の分類です。正式なMBTI検査や医学的な診断ではありません。4軸は順に **D 総監督 / C 伴走共創**、**S 仕様構造 / V 直観試作**、**A 懐疑監査 / T 信頼加速**、**F 多刀流 / M 一点深化** です。

| コード | 自分で方向を決める D | コード | 対話しながら決める C |
| --- | --- | --- | --- |
| DSAF | 多面統率の設計参謀 | CSAF | 冷静な編集デスク |
| DSAM | 鉄壁の仕様アーキテクト | CSAM | 深掘りの壁打ち参謀 |
| DSTF | 高速ライン工場長 | CSTF | 自在な知的マネージャー |
| DSTM | 一点突破の艦長 | CSTM | 丁寧な研究パートナー |
| DVAF | 多AI総監督 | CVAF | 審美眼の共同演出家 |
| DVAM | 孤高の鬼ディレクター | CVAM | 静かな職人プロデューサー |
| DVTF | 爆速プロトタイプ開拓者 | CVTF | 閃きの雑談クリエイター |
| DVTM | 熱血の単独プロデューサー | CVTM | 共鳴型の旅する探究者 |

[全16タイプの特徴と落とし穴](skills/ai-karute/references/schema_and_types.md)

## サンプルとテスト

リポジトリ直下で[架空のサンプル](examples/sample_minato.json)を検査し、新しい出力先に書き出せます。自分の履歴は使いません。

```bash
python -B -X utf8 skills/ai-karute/scripts/build.py --sample --check
python -B -X utf8 skills/ai-karute/scripts/build.py --sample --out-dir dist/sample
```

PDFとMP4の両方が必要な場合は、出力コマンドに `--require-pdf --require-video` を追加すると、生成できなかった場合に終了コードで判別できます。テストもリポジトリ直下から実行します。

```bash
python -B -X utf8 -m unittest discover -s tests -v
```

## ライセンス

[MIT ライセンス](LICENSE)

---

<a id="english"></a>

## English

**AI Karute v2** turns your own messages to AI into two separate Japanese deliverables.

- **Private report** — Seven chapters in standalone HTML and an A4 PDF. Explore how you make decisions, where a strength can work against you, and what to try over the next 30 days.
- **Sharing kit** — A separate HTML page, a [19-second video](assets/demo-reel.mp4), [five cards](assets/preview-grid.png) and a draft X post. The fourth scene pairs two strengths with two pitfalls. The demo uses fictional data.

Paste the single block in [PROMPT.md](PROMPT.md) into ChatGPT, Claude or Gemini, or install [the agent skill](skills/ai-karute) with `npx skills add yebisu0529-ship-it/ai-karute --skill ai-karute` and invoke `/ai-karute`. Local PDF export requires Chrome, Edge or Chromium. MP4 export requires Pillow, FFmpeg with libx264 and a Japanese font.

The scripts run locally. Excerpts read by an agent are processed under the same terms as your chat. Review the [privacy controls](skills/ai-karute/references/privacy.md) and every file in `public/` before sharing. Keep the parent folder private. Nothing is posted automatically. The profiles are for reflection and have no diagnostic value.

[MIT License](LICENSE)
