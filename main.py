import sys

if __name__ == '__main__':
    if '--vision-self-test' in sys.argv:
        import traceback
        from pathlib import Path
        log = Path.cwd() / 'build' / 'vision-self-test.txt'
        log.parent.mkdir(parents=True, exist_ok=True)
        try:
            from app.vision_runtime import load_vision
            torch, vision = load_vision()
            # Exercise the native CPU operator as well as importing it.
            boxes = torch.tensor([[0., 0., 1., 1.]])
            vision.ops.nms(boxes, torch.tensor([1.]), 0.5)
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
            log.write_text(f'OK torch={torch.__version__} torchvision={vision.__version__}', encoding='utf-8')
        except Exception:
            log.write_text(traceback.format_exc(), encoding='utf-8')
            sys.exit(1)
    else:
        from app.main import main
        main()
