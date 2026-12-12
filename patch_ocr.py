from pathlib import Path

root = Path("VoteHeartCollageAndroid")
gradle_path = root / "app/build.gradle.kts"
gradle = gradle_path.read_text()
latin_dep = 'implementation("com.google.mlkit:text-recognition:16.0.1")'
korean_dep = 'implementation("com.google.mlkit:text-recognition-korean:16.0.1")'
if korean_dep not in gradle:
    if latin_dep not in gradle:
        raise SystemExit("ML Kit dependency not found")
    gradle = gradle.replace(latin_dep, latin_dep + "\n    " + korean_dep)
    gradle_path.write_text(gradle)

source_path = root / "app/src/main/java/com/example/voteheart/MainActivity.kt"
source = source_path.read_text()
latin_import = "import com.google.mlkit.vision.text.latin.TextRecognizerOptions"
korean_import = "import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions"
if korean_import not in source:
    source = source.replace(latin_import, latin_import + "\n" + korean_import)

start = source.index("    private fun makeCollage() {")
end = source.index("    private fun resizeForMemory", start)
replacement = '''    private fun makeCollage() {
        if (selectedUris.isEmpty()) {
            status.text = "먼저 인증서 이미지를 선택해 주세요."
            return
        }
        val names = nicknameInput.text.toString().lines().map { it.trim() }
            .filter { it.isNotEmpty() }
        val latinRecognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        val koreanRecognizer = TextRecognition.getClient(KoreanTextRecognizerOptions.Builder().build())
        val results = mutableListOf<Bitmap>()
        status.text = "한글·영문·숫자를 분석하고 있어요…"
        processNext(0, names, latinRecognizer, koreanRecognizer, results)
    }

    private fun processNext(
        index: Int,
        names: List<String>,
        latinRecognizer: com.google.mlkit.vision.text.TextRecognizer,
        koreanRecognizer: com.google.mlkit.vision.text.TextRecognizer,
        results: MutableList<Bitmap>
    ) {
        if (index >= selectedUris.size) {
            latinRecognizer.close()
            koreanRecognizer.close()
            processed.clear()
            processed.addAll(results)
            finalCollage = buildGrid(results, watermarkInput.text.toString())
            preview.setImageBitmap(finalCollage)
            status.text = "완료! 결과를 확인한 뒤 저장하세요."
            return
        }
        try {
            val uri = selectedUris[index]
            val sourceBitmap = contentResolver.openInputStream(uri).use { BitmapFactory.decodeStream(it) }
                ?: throw IllegalArgumentException("이미지를 읽을 수 없습니다.")
            val bitmap = resizeForMemory(sourceBitmap)
            val image = InputImage.fromBitmap(bitmap, 0)
            latinRecognizer.process(image)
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
                            status.text = "한글 인식 실패 이미지가 있어요. 반드시 직접 확인하세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                }
                .addOnFailureListener {
                    koreanRecognizer.process(image)
                        .addOnSuccessListener { koreanText ->
                            results.add(maskText(bitmap, koreanText, names))
                            status.text = "영문 인식 실패 이미지가 있어요. 반드시 직접 확인하세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                        .addOnFailureListener {
                            results.add(bitmap.copy(Bitmap.Config.ARGB_8888, true))
                            status.text = "OCR에 실패한 이미지가 있어요. 반드시 직접 확인하세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                }
        } catch (e: Exception) {
            status.text = "이미지 처리 오류"
            latinRecognizer.close()
            koreanRecognizer.close()
        }
    }

'''
source = source[:start] + replacement + source[end:]

start = source.index("    private fun maskText(")
end = source.index("    private fun drawSticker", start)
mask = r'''    private fun maskText(bitmap: Bitmap, text: Text, names: List<String>): Bitmap {
        val output = bitmap.copy(Bitmap.Config.ARGB_8888, true)
        val canvas = Canvas(output)
        val sticker = stickerBitmap ?: return output
        val containsNumber = Regex(".*\\p{N}+.*")
        for (block in text.textBlocks) {
            for (line in block.lines) {
                val lineText = line.text
                val nicknameFound = names.any { name ->
                    name.isNotBlank() && lineText.contains(name, ignoreCase = true)
                }
                if (nicknameFound) {
                    line.boundingBox?.let { drawSticker(canvas, sticker, it, output.width, output.height) }
                    continue
                }
                var maskedAnyElement = false
                for (element in line.elements) {
                    val hasNumber = containsNumber.matches(element.text)
                    val hasNickname = names.any { name ->
                        name.isNotBlank() && element.text.contains(name, ignoreCase = true)
                    }
                    if (hasNumber || hasNickname) {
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
        return output
    }

'''
source = source[:start] + mask + source[end:]
source_path.write_text(source)
print("Korean OCR and numeric masking patch applied")
