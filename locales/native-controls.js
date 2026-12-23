// Translate framework-owned uploader labels. Only known text nodes inside the
// dropzone are touched, so uploaded filenames and source content stay intact.
if (!window.sfiUploaderLabels) {
    const strings = new Map([
        ["Upload", "رفع الملفات"],
        ["Browse files", "اختيار الملفات"],
        ["Drag and drop files here", "اسحب الملفات وأفلتها هنا"],
        ["25MB per file", "25 ميغابايت لكل ملف"],
        ["25MB per file • PDF", "ملفات PDF · حتى 25 ميغابايت لكل ملف"],
        ["Limit 25MB per file • PDF", "ملفات PDF · حتى 25 ميغابايت لكل ملف"],
    ]);
    const english = new WeakMap();
    window.sfiUploaderLabels = () => {
        const arabic = document.documentElement.lang === "ar";
        document.querySelectorAll('[data-testid="stFileUploaderDropzone"]').forEach(dropzone => {
            const input = dropzone.querySelector('input[type="file"]');
            if (input) input.setAttribute("aria-label", arabic ? "رفع ملفات الإفصاح" : "file upload");
            const walker = document.createTreeWalker(dropzone, NodeFilter.SHOW_TEXT);
            while (walker.nextNode()) {
                const node = walker.currentNode;
                const text = node.nodeValue.trim();
                const original = strings.has(text) ? text : english.get(node);
                if (!strings.has(original)) continue;
                english.set(node, original);
                const label = arabic ? strings.get(original) : original;
                if (node.nodeValue !== label) node.nodeValue = label;
            }
        });
    };
    const observer = new MutationObserver(window.sfiUploaderLabels);
    observer.observe(document.body, {childList: true, characterData: true, subtree: true});
    observer.observe(document.documentElement, {attributes: true, attributeFilter: ["lang"]});
}
window.sfiUploaderLabels();
