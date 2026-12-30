# AIカルテ（ai-karute）

日本語 / [English](#english) · [Web版のプロンプト](PROMPT.md) · [スキルの手順](skills/ai-karute/SKILL.md)

**今年、AIに何を任せて、どこで「やっぱり自分で決める」と言った？**

AIとの会話から、あなたの頼み方と直し方を振り返ります。2026年に繰り返したクセを、2027年の最初の30日で試せる行動にまとめます。

<img src="assets/preview-grid.png" alt="AIカルテ 5シーンカード見本">

[10秒デモ動画（MP4）](assets/demo-reel.mp4) も同梱しています。

見本は架空のミナトさんです。対AI MBTIは **CSAF・冷静な編集デスク**。論点の交通整理と出典の裏取りが得意です。そのぶん、確認事項を丁寧に広げすぎて公開が遅れがちになることもあります。

そこで来年の一手は、**調査45分タイマーで、7割確認できたらまず公開する**。自分の強みがどんなときに裏目に出るかまで、1枚のカルテで見返せます。

## 2つの始め方

### 1. Web版を30秒で始める

1. [PROMPT.md](PROMPT.md) を開き、枠の右上にあるコピーボタンを押します。
2. 普段使う ChatGPT、Claude、Gemini の会話に貼って送ります。
3. 届いたHTMLをダウンロードして、ブラウザーで開きます。

AIが読める履歴は環境によって違います。履歴が見えないときは、最初の依頼、途中の訂正、最後に決めたことが分かる自分の発言を、固有名詞や秘密を除いて渡してください。貼り付けた内容は利用中のサービスで処理されます。

### 2. エージェントにローカルの履歴から作ってもらう

Claude Code、Codex、Antigravity、Gemini CLI など、スキルを読み込んで Python 3 を実行できる環境で使います。

```bash
npx skills add yebisu0529-ship-it/ai-karute --skill ai-karute
```

Claude Code のプラグインマーケットプレースから入れる場合は、次のコマンドを使います。

```text
/plugin marketplace add yebisu0529-ship-it/ai-karute
```

手動なら [スキルのフォルダー](skills/ai-karute) を中身ごと、利用中のエージェントが読む場所にコピーします。配置例は `.agents/skills/ai-karute/` または `.claude/skills/ai-karute/` です。

```text
/ai-karute
```

スラッシュコマンドがない環境では「ai-karute を使ってAIカルテを作って」と伝えます。最初からテーマや除外条件も指定できます。

```text
/ai-karute 2026年の公開用をすぐ作って。来年は試作品を人に見せるところまで進めたい。demo-a フォルダーは除外して。
```

12月は今年の振り返りと来年の計画、1月は昨年の振り返りと今年の計画を作ります。ほかの月は期間を指定でき、省略すると直近1年が対象です。

## Xに載せる10秒動画を保存する

| 保存方法 | 手順 |
| --- | --- |
| AIから直接MP4をもらう | `ai-karute-2026-x.mp4` をダウンロードします。1080×1080、30fps、5シーンで10秒。Web版ではファイル生成と動画の書き出しができる環境が必要です。 |
| HTMLから保存する | `ai-karute-2026.html` をブラウザーで開き、「X用ショート動画を保存（10秒）」を押します。保存形式はブラウザーの録画機能によりMP4またはWebMになります。 |

スキル版で動画とPNGを直接作るには **Pillow、FFmpeg（libx264対応）、日本語フォント** が必要です。フォントが見つからない場合は環境変数 `AI_KARUTE_FONT` にフォントファイルを指定します。動画を生成できなかった場合も、HTMLからの保存を試せます。

録画に対応していないブラウザーでも、HTMLの「今のカードをPNG保存」と「Xポスト文をコピー」が使えます。スキル版では `preview-grid.png` で一覧を確認して `cards/` の5枚から選べます。`x-post.txt` の返信用メモは本文から分けてあります。投稿は本人が行います。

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

[16タイプの特徴と、AIに任せるときの落とし穴](skills/ai-karute/references/schema_and_types.md)も読めます。「上位1%」は来年の目標を考えるための表現です。利用者の順位は測っていません。

## 公開する前に

- 分析の根拠は本人が書いた言葉です。AIの回答やメモリ、貼り付けた記事やコードを除き、短い作業指示から普段の人柄を決めつけないようにしています。
- スクリプトは会話ログをローカルで読み、認証ファイルやCookieには触れません。**エージェントが読む抜粋は通常のチャットと同じ条件でモデルに処理されます。**
- 公開セーフ設定 `publicSafe: true` が既定です。`--skip-projects` で集計対象を絞り、`--forbidden` で成果物に残したくない語を検査できます。個人や仕事を特定できる情報が残っていないか、投稿前に必ず確認してください。

[プライバシーと除外方法](skills/ai-karute/references/privacy.md) に、読み取り範囲、自動で伏せる情報、一時ファイルの扱いをまとめています。

## 自分の履歴を使わずに試す

リポジトリ直下で [架空のサンプル](examples/sample_minato.json) から生成できます。出力先には新しいフォルダーを指定してください。

```bash
python -B -X utf8 skills/ai-karute/scripts/build.py --sample --out-dir dist/sample
```

テストもリポジトリ直下で実行します。

```bash
python -B -X utf8 -m unittest discover -s tests -v
```

## 謝辞とライセンス

AIとの1年を振り返るという Peter Yang 氏の [`/wrapped`](https://github.com/petergyang/wrapped) に着想を得て、日本向けにゼロから設計しました。アイデアを公開してくださった Peter Yang 氏に感謝します。

[MIT ライセンス](LICENSE) で公開しています。

---

<a id="english"></a>

## English

**AI Karute** turns your own messages to AI into a Japanese year-in-review, a 16-type collaboration profile and a 30-day plan for 2027. The preview uses fictional data. The types describe how you work with AI and have no diagnostic or ranking value.

**On the web**, copy the single block in [PROMPT.md](PROMPT.md) into ChatGPT, Claude or Gemini. If the assistant cannot see your history, share a few anonymized messages showing what you asked for, changed and accepted.

**With a local agent**, install the skill and invoke `/ai-karute` or ask the agent to use `ai-karute`. You can also copy [the entire skill folder](skills/ai-karute) into your agent’s skills directory.

```bash
npx skills add yebisu0529-ship-it/ai-karute --skill ai-karute
```

Open the standalone HTML, download the 10-second MP4 if available, or record the five scenes in your browser. The recording format depends on browser support. Local rendering of the MP4 and PNG cards requires Pillow, FFmpeg with libx264 and a Japanese font.

The scripts read local logs without changing them. Excerpts the agent reads are processed under the same terms as your chat. [Privacy controls](skills/ai-karute/references/privacy.md) help reduce exposure. Review every file before sharing. Nothing is posted automatically.

Inspired by Peter Yang’s [`/wrapped`](https://github.com/petergyang/wrapped) and designed from scratch for Japanese users. [MIT License](LICENSE).
