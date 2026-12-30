"""Local multilingual VLM plus user-labelled Yi visual references."""
from .paths import get_resource_path

class NuosuOCR:
    def __init__(self, model_path=None, device=None):
        self.path = model_path or get_resource_path('models/Qwen2.5-VL-3B-Instruct')
        self.device = device
        self.model = self.processor = None
        self.references = []

    def load(self):
        import torch
        # Qwen's AutoProcessor also resolves its video processor, even for still images.
        try:
            import torchvision
        except (ImportError, OSError, RuntimeError) as exc:
            raise RuntimeError('torchvision 缺失或与 PyTorch 不兼容，请使用修复后的完整构建包重新安装。') from exc
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        if not (self.path / 'config.json').is_file():
            raise FileNotFoundError(f'模型缺失：{self.path}，请先下载模型')
        self.device = self.device or ('cuda' if torch.cuda.is_available() else 'cpu')
        dtype = torch.float16 if self.device.startswith('cuda') else torch.float32
        self.processor = AutoProcessor.from_pretrained(str(self.path), min_pixels=256*28*28, max_pixels=1280*28*28, local_files_only=True)
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(str(self.path), torch_dtype=dtype, local_files_only=True).to(self.device).eval()

    def set_references(self, references):
        # Small labelled crops are provided as visual examples, not as ground truth.
        self.references = references

    def recognize(self, image):
        import torch
        from PIL import Image, ImageDraw, ImageFont
        if self.model is None: self.load()
        content = []
        # Limit the reference sheet to keep page inference bounded.
        if self.references:
            refs = self.references[:32]
            sheet = Image.new('RGB', (640, ((len(refs)+3)//4)*110), 'white')
            draw = ImageDraw.Draw(sheet)
            font = ImageFont.truetype('DejaVuSans.ttf', 20) if False else None
            # Labels are supplied in text to avoid missing Yi fonts in the sheet.
            labels=[]
            for i,(label,crop) in enumerate(refs):
                x=(i%4)*160; y=(i//4)*110
                crop=crop.convert('RGB'); crop.thumbnail((145,75))
                sheet.paste(crop,(x+5,y+5)); draw.text((x+5,y+82),str(i+1),fill='black')
                labels.append(f'{i+1}={label}')
            content.extend([{'type':'image','image':sheet}, {'type':'text','text':'Reference glyphs, numbered by row: '+ '; '.join(labels)}])
        content.extend([{'type':'image','image':image.convert('RGB')}, {'type':'text','text':'Transcribe this page exactly in reading order. Preserve Chinese, Latin letters, punctuation and Nuosu Yi characters. Use the reference glyphs when applicable; do not invent text. Output only the transcription.'}])
        messages=[{'role':'user','content':content}]
        inputs=self.processor.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pt').to(self.device)
        with torch.inference_mode():
            out=self.model.generate(**inputs,max_new_tokens=4096,do_sample=False)
        generated=out[:,inputs.input_ids.shape[1]:]
        return self.processor.batch_decode(generated,skip_special_tokens=True,clean_up_tokenization_spaces=False)[0].strip()
