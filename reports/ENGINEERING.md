# Which inspections deserve another look?

On the official test, five defective surfaces made it through the fixed INT8 policy. All five initial scores fell below the 0.10 zoom trigger. The lowest was 0.0045. A second pass could never help these cases under that rule.

I kept the [original test results](RESULTS.md) intact. The experiments below came after inspecting those mistakes. They use 373 validation images, including 40 defects. Validation also guided model selection, so these comparisons are exploratory.

## Giving the agent one decision

I used Qwen2.5-0.5B-Instruct on CPU as a router. It received a rounded score, mask area and count, and selected the highest logit among three letters. LangGraph executed at most one check. The model never saw the pixels, reference labels or file names. A logistic calibrator fitted on 466 separate cases determined whether the proposed decision could go through.

Qwen chose to stop 320 times, zoom 53 times and flip zero times. The validation run took 16.58 seconds, including image loading, vision, routing and checks, with batches of up to 12 prompts. There were no paid calls. This measurement excludes model startup and HTTP. [Router results](router.json)

The calibrated policy suspended 371 decisions. Its zero misses tell us very little because it automated just two cases. I then ranked all 373 cases by risk, putting conflicts first, and sent the top 28 to review. This second exercise assumes the whole batch is available. It cannot be used as an online safety threshold.

## Spending the same review budget

| Policy | Reviews | Defects passed | Good surfaces rejected |
|---|---:|---:|---:|
| Raw INT8 | 0 | 4 | 18 |
| Fixed zoom with calibration | 28 | 4 | 6 |
| Qwen ranking | 28 | 4 | 4 |
| Distance to normal patches | 28 | 2 | 17 |
| MC dropout | 28 | 2 | 14 |
| Ensemble spread | 28 | 3 | 15 |
| Disagreement with a second network | 28 | 4 | 6 |
| Learned error probability | 28 | 4 | 9 |
| Distance to the decision boundary | 28 | 4 | 9 |
| Split conformal prediction | 10 | 4 | 15 |

The fixed and Qwen policies average the available views. The other rankings keep the first U-Net verdict and change only the review order. The extra eight false rejects from MC dropout buy two fewer misses compared with the fixed policy. With equal review costs and ignoring compute, the break-even point is four false rejects per miss. The estimate rests on two images.

- **Patch memory.** A frozen ImageNet ResNet-18 produces layer 2 and 3 descriptors. A PatchCore-inspired baseline keeps 512 farthest-first patches from 96 normal training images. The most unusual patch sets the score using nearest-neighbour cosine distance.
- **Uncertainty.** Five separately initialized MLP heads share that frozen encoder. The ensemble uses their standard deviation. MC dropout uses 30 stochastic passes through one head. These are inexpensive approximations to training five complete segmenters.
- **Learned policy.** Logistic regression estimates first-pass errors from the score, margin and patch distance using calibration labels.
- **Conformal sets.** With nonconformity equal to one minus the true-class score, the finite-sample 95% quantile was 0.6322. The reference label fell inside 94.9% of validation sets. Non-singletons went to review. Marginal coverage does not bound the defect miss rate.

[Machine-readable results and all five seeds](study.json)

## Choosing the next 100 labels

For each of five seeds I sampled 100 labelled training images and hid the remaining training labels. I selected another 100, revealed their existing annotations and refitted a logistic classifier. All methods used the same frozen features, scaled on the training pool. The validation set stayed outside the acquisition pool.

| Acquisition | Mean validation AP |
|---|---:|
| Starting point | 0.641 |
| Random | 0.663 |
| Committee disagreement | 0.694 |
| Farthest-first diversity | 0.719 |
| Closest to 0.5 | 0.730 |

This measures label selection for an auxiliary classifier. It says nothing about how many real operator hours were saved. The local API accepts fresh reviews separately.

## When the camera changes

I applied six severe perturbations to the same 40 normal and 40 defective validation images. An optional guard compares grayscale mean, contrast and horizontal pixel variation with calibration medians. It requests review when the largest robust standardized deviation exceeds the 99th empirical percentile of calibration distances.

On clean images, the guard raised reviews from 7 to 13. Under strong JPEG compression it reduced misses from 30 to 8, requiring 63 reviews. Severe blur, motion, darkness, noise and rotation each triggered review on the entire batch.

I also ran the frozen pipeline on all 399 images from [KolektorSDD](https://www.vicos.si/resources/kolektorsdd/), without adapting the model. The detector rejected every surface, including all 347 normal ones. Image AP fell to 0.140. The guard escalated all 399. That's a useful stop signal, but the model cannot inspect this second product reliably.

[Stress results](stress.json) · [Inference and load test setup](../ops/README.md)
