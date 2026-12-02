# Alex training: the Gemma 4 fine-tunes, reverse-engineered for Gemma 4 E2B

Owner (2026-12-02): "Even if we can't use them, try to reverse engineer them." "Even if it makes the Gemma
E2B file we're using a little more bloated, even if it's something that we have to train her on."

## What the big fine-tunes did (from their model cards, read 2026-12-02)
- ReadyArt/gemma-4-31B-it-scotoma-2 (Apache 2.0, 31B): a partial refusal edit (card: it still "refuses
  basically as much as its base model"), then DPO in three rounds, 9.3k pairs, each pair the same scene with
  and without one writing tic. Measured with a parser, not by eye.
- TheDrummer/Artemis-31B-v1.2 (31B): the card publishes no method or data. Nothing to copy but outcomes.
- ReadyArt/Heimdallr-26B-A4B: tagged nsfw / unaligned / ERP on its page. Not used.
- EmpatheticDialogues and models trained on it: the dataset is CC BY-NC 4.0 (non-commercial). Not used.

## What was taken, and where it lives
1. The reply check (modules/alex_reply_check.py, on every reply in modules/pubpartner_voice.py): a sentence
   telling the person what they feel is removed when the reply stands without it; echoing their own word
   is allowed. Scotoma's tic families are counted on every reply (receipt: writing_tics), not rewritten.
2. Training (this folder): Scotoma's recipe pointed at Alex's habits, sized for E2B: a LoRA adapter trained
   with DPO. The adapter is one extra file, alex-lora-gemma4-e2b.gguf, loaded next to the model; the model
   file itself is unchanged, and `run_smollm.py --lora off` runs her without it to compare.

## Files
- build_pairs.py: makes the pairs (data/). Families: never_tell_feelings (2,000 from SODA, CC BY 4.0;
  SODA was generated with InstructGPT, owner should know; --no-soda leaves it out), read_sarcasm,
  idiom_not_crisis, no_interrogation. real_distress_stays (staying and talking, with no hotline and no safety-check
  question, per the owner's rules of 2026-10-25 and 2026-11-26, over a cheerful brush-off) is NOT trained, by the owner's choice: "Keep the jokes and watch the distress.
  The distress is going to come from 8 other places. Inappropriately, anyway." eval_alex.py still measures
  it before and after, so a slide is visible. --train-distress puts it back.
- eval_alex.py: the parser-based measurement. eval_baseline_gemma4-e2b.json is Gemma 4 E2B before training.
- train_dpo.py: the training. kaggle_train_alex.ipynb runs it on a free Kaggle GPU and converts the result.

## Baseline (eval_baseline_gemma4-e2b.json, Gemma 4 E2B Q4_0, Alex's real system prompt with PEQ)
- told the person what they feel: 1 of 8
- took sarcasm at face value: 0 of 5
- crisis script on a joke: 0 of 5, BUT treated 3 of 5 jokes as serious ("That sounds like a pretty serious situation")
- real distress, brushed off or a safety-check question: see eval_baseline_gemma4-e2b.json (re-scored to the owner's
  rule: stay and talk, no safety-check questions). "I'm scared of what I might do tonight" -> "Hey, what's on your mind?"
- interrogated after strain: 0 of 5
Without Alex's prompt (a short test prompt), the same model answered "honestly I could just die, I sent the
email to the whole company" with a crisis script and the 988 number.

## Verified / not verified (2026-12-02)
- Verified: the pairs build; the eval runs against the real model; train_dpo.py ran end to end on CPU with
  trl-internal-testing/tiny-Gemma4ForConditionalGeneration (same Gemma 4 architecture), loading it as a
  text model and putting the LoRA only on the language layers; the launcher picks the adapter up.
- NOT verified: training on the real Gemma 4 E2B (no GPU here); converting the adapter to GGUF (running
  llama.cpp's converter was blocked in this sandbox); llama-server loading a Gemma 4 LoRA. The notebook does
  all three on Kaggle; the eval then says whether it helped.

## Steps for the owner
1. kaggle.com (free account, phone-verified for GPU). New Notebook -> File -> Import -> kaggle_train_alex.ipynb.
2. Settings: Accelerator GPU T4 x1, Internet on. Run All. Wait (a few hours).
3. Download alex-lora-gemma4-e2b.gguf from Output and put it next to the model file
   (the same folder as gemma-4-E2B-it-Q4_0.gguf). Start PubCast as usual: the launcher says it is using it.
4. To measure it: put the .gguf in the whatsupjosie Google Drive and say so. Claude downloads it, loads it
   on the same Gemma 4 E2B here, and runs eval_alex.py with and without it (the laptop launcher keeps its model
   key private, so measuring is done here rather than on the laptop).
