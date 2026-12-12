from pathlib import Path
root = Path("VoteHeartCollageAndroid")
gp = root / "app/build.gradle.kts"
g = gp.read_text()
dep = 'implementation("com.google.mlkit:text-recognition:16.0.1")'
if "text-recognition-korean" not in g:
    g = g.replace(dep, dep + '\n    implementation("com.google.mlkit:text-recognition-korean:16.0.1")')
    gp.write_text(g)
p = root / "app/src/main/java/com/example/voteheart/MainActivity.kt"
s = p.read_text()
s = s.replace("import com.google.mlkit.vision.text.latin.TextRecognizerOptions",
              "import com.google.mlkit.vision.text.latin.TextRecognizerOptions\nimport com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions")
s = s.replace('''        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        val results = mutableListOf<Bitmap>()
        status.text = "이미지를 분석하고 있어요…"
        processNext(0, names, recognizer, results)''',
'''        val latinRecognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        val koreanRecognizer = TextRecognition.getClient(KoreanTextRecognizerOptions.Builder().build())
        val results = mutableListOf<Bitmap>()
        status.text = "한글·영문·숫자를 분석하고 있어요…"
        processNext(0, names, latinRecognizer, koreanRecognizer, results)''')
s = s.replace('''        recognizer: com.google.mlkit.vision.text.TextRecognizer,
        results: MutableList<Bitmap>
    ) {
        if (index >= selectedUris.size) {
            recognizer.close()''',
'''        latinRecognizer: com.google.mlkit.vision.text.TextRecognizer,
        koreanRecognizer: com.google.mlkit.vision.text.TextRecognizer,
        results: MutableList<Bitmap>
    ) {
        if (index >= selectedUris.size) {
            latinRecognizer.close()
            koreanRecognizer.close()''')
old = '''            recognizer.process(image)
                .addOnSuccessListener { text ->
                    results.add(maskText(bitmap, text, names))
                    status.text = "인식 중… \${index + 1}/\${selectedUris.size}"
                    processNext(index + 1, names, recognizer, results)
                }
                .addOnFailureListener {
                    results.add(bitmap.copy(Bitmap.Config.ARGB_8888, true))
                    status.text = "일부 이미지의 글자 인식에 실패했어요. 해당 이미지를 반드시 직접 확인하세요."
                    processNext(index + 1, names, recognizer, results)
                }'''
new = '''            latinRecognizer.process(image)
                .addOnSuccessListener { latinText ->
                    val latinMasked = maskText(bitmap, latinText, names)
                    koreanRecognizer.process(image)
                        .addOnSuccessListener { koreanText ->
                            results.add(maskText(latinMasked, koreanText, names))
                            status.text = "한글·영문·숫자 인식 중…"
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                        .addOnFailureListener {
                            results.add(latinMasked)
                            status.text = "한글 인식에 실패한 이미지가 있어요. 저장 전 직접 확인해 주세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                }
                .addOnFailureListener {
                    koreanRecognizer.process(image)
                        .addOnSuccessListener { koreanText ->
                            results.add(maskText(bitmap, koreanText, names))
                            status.text = "영문 인식에 실패한 이미지가 있어요. 결과를 직접 확인해 주세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                        .addOnFailureListener {
                            results.add(bitmap.copy(Bitmap.Config.ARGB_8888, true))
                            status.text = "일부 이미지의 글자 인식에 모두 실패했어요. 반드시 직접 확인하세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                }'''
s = s.replace(old, new)
s = s.replace('''            status.text = "이미지 처리 오류: \${e.message}"
            recognizer.close()''',
'''            status.text = "이미지 처리 오류"
            latinRecognizer.close()
            koreanRecognizer.close()''')
start = s.find('        val numeric = Regex(".*\\\\d+.*")')
if start < 0:
    raise SystemExit("numeric matcher not found")
end = s.index('        return output\n    }\n\n    private fun drawSticker', start)
body = r'''        val containsNumber = Regex(".*\\p{N}+.*")
        for (block in text.textBlocks) {
            for (line in block.lines) {
                val lineText = line.text
                val lowerLine = lineText.lowercase(Locale.ROOT)
                val nicknameLineMatch = names.any { lowerLine.contains(it.lowercase(Locale.ROOT)) }
                if (nicknameLineMatch) {
                    line.boundingBox?.let { drawSticker(canvas, sticker, it, output.width, output.height) }
                    continue
                }
                var maskedAnyElement = false
                for (element in line.elements) {
                    if (containsNumber.matches(element.text) || names.any { element.text.contains(it, ignoreCase = true) }) {
                        element.boundingBox?.let {
                            drawSticker(canvas, sticker, it, output.width, output.height)
                            maskedAnyElement = true
                        }
                    }
                }
                if (containsNumber.matches(lineText) && !maskedAnyElement) {
                    line.boundingBox?.let { drawSticker(canvas, sticker, it, output.width, output.height) }
                }
            }
        }
'''
s = s[:start] + body + s[end:]
p.write_text(s)
print("patched")
