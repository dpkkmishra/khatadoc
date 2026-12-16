"""Batched visual prompts with a smaller-batch retry on CUDA memory pressure."""


def generate(model, prompts, limit):
    import torch

    model.processor.tokenizer.padding_side = "left"
    batch = model.processor.apply_chat_template(
        prompts,
        **getattr(model, "template_options", {}),
        tokenize=True,
        processor_kwargs={"padding": True},
        add_generation_prompt=True,
        return_dict=True,
        return_tensors="pt",
    ).to(model.model.device)
    with torch.inference_mode():
        outputs = model.model.generate(**batch, max_new_tokens=limit, do_sample=False)
    return model.processor.batch_decode(
        outputs[:, batch["input_ids"].shape[1] :], skip_special_tokens=True
    )


def predict(model, prompts, limit):
    import torch

    try:
        return generate(model, prompts, limit)
    except torch.cuda.OutOfMemoryError:
        if len(prompts) == 1:
            raise
    torch.cuda.empty_cache()
    mid = len(prompts) // 2
    return predict(model, prompts[:mid], limit) + predict(model, prompts[mid:], limit)
