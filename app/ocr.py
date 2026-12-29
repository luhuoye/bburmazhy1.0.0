from .paths import get_resource_path

class NuosuOCR:
    def __init__(self, model_path=None, device='cpu'):
        self.path = model_path or get_resource_path('models/NuosuBburma-OCR')
        self.device = device
        self.model = self.processor = None
    def load(self):
        import paddle
        from paddleformers.transformers import AutoModelForConditionalGeneration, AutoProcessor
        from paddleformers.generation import GenerationConfig
        if not (self.path / 'config.json').is_file(): raise FileNotFoundError(f'模型不完整：{self.path}')
        paddle.set_device(self.device)
        self.processor = AutoProcessor.from_pretrained(str(self.path))
        self.model = AutoModelForConditionalGeneration.from_pretrained(str(self.path), convert_from_hf=True)
        self.model.eval()
        self.config = GenerationConfig(do_sample=False,bos_token_id=1,eos_token_id=2,pad_token_id=0,use_cache=True)
    def recognize(self, image):
        import paddle
        if self.model is None: self.load()
        messages = [{'role':'user','content':[{'type':'image','image':image.convert('RGB')},{'type':'text','text':'OCR:'}]}]
        inputs = self.processor.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pd')
        with paddle.no_grad():
            outputs = self.model.generate(**inputs,generation_config=self.config,max_new_tokens=4096)
        return self.processor.decode(outputs[0].tolist()[0],skip_special_tokens=True).strip()
