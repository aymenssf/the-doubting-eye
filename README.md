# The Doubting Eye

A defect detector can only zoom in on a scratch if it notices something in the first place. On part 20969, a real scratch scored 0.0059. The zoom threshold was 0.10. The part passed.

This project looks at when to trust a surface inspection, when to run a second check and when to leave the decision to an operator.

[Watch the 40-second demo](reports/tour.mp4) · [Read the experiments](reports/ENGINEERING.md) · [Guide en français](GUIDE.fr.md)

![A surface inspection that went to review after the zoom changed the score from 0.9698 to 0.0217](reports/conflict.png)

## Try three inspections

With Node 24 and npm installed, run the following from the repository root.

```sh
make console
```

Open `console/dist/index.html` in a browser. Decide whether to accept, reject or review each part, then drag the divider to compare the scan with the evidence. The demo replays real predictions offline, in English or French. It needs no model weights or API key.

For live inference, follow the [setup guide](ops/README.md). The local API stores images, masks, timings and decisions together. See [data handling](SECURITY.md) before uploading private images.

## What happened on the test set

On the official KSDD2 test, the fixed INT8 policy made **941 automatic decisions out of 1,004**. It passed 5 of 110 defective parts and rejected 11 clean ones. The other 63 inspections went to review.

| Reference | Passed | Rejected | Sent to review |
|---|---:|---:|---:|
| Clean | 830 | 11 | 53 |
| Defective | 5 | 95 | 10 |

One more missed defect would have put the miss rate over 5%. The 95% interval runs from 1.5% to 10.3%. The system also rejected every clean part on a different dataset. These results are specific to the images and conditions tested.

[Full results](reports/RESULTS.md) · [Ten mistakes in pictures](reports/failures/README.md) · [Transfer test](reports/stress.json)

## Who should choose the second check?

The fixed rule orders a zoom whenever the first score reaches 0.10. I also tried giving a local Qwen model three options. It could zoom in, check a mirrored view or stop. It saw the score, mask area and region count. Code handled the verdict.

After calibration, the Qwen pipeline asked an operator to review 371 of 373 validation images. To see whether it could at least pick out the hardest cases, I ranked the batch by risk and limited each method to 28 reviews.

| Validation, 40 defects | Missed defects | Good parts rejected |
|---|---:|---:|
| Fixed zoom | 4 | 6 |
| Qwen ranking | 4 | 4 |
| MC dropout on an auxiliary network | 2 | 14 |

I kept the fixed rule as the default. Running a language model on every image saved two false rejects in this comparison. The auxiliary network caught two more defects at the cost of eight additional false rejects. The [study](reports/ENGINEERING.md) explains how the rankings were built and where they fall short.

## Runtime

The segmenter is a U-Net with a ResNet-18 encoder. ONNX INT8 quantization reduced the model from 49.82 to 12.61 MB and increased CPU throughput from 20.2 to 83.9 images/s. Image average precision was 0.953 after quantization.

The complete FastAPI request also fetches rules through MCP, runs the LangGraph checks and saves the evidence. With four local clients, the [load test](reports/load.csv) recorded 594 completed inspections and a p95 latency of 120 ms.

## Data

Kolektor Group and ViCoS Lab provided [KSDD2](https://www.vicos.si/resources/kolektorsdd2/) and [KolektorSDD](https://www.vicos.si/resources/kolektorsdd/). The adapted scans, masks, crops and videos are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Keep the credits with the visuals. This is a noncommercial research prototype.

Source papers are Božič, Tabernik and Skočaj, *Mixed supervision for surface-defect detection* (2021), and Tabernik, Šela, Skvarč and Skočaj, [*Segmentation-Based Deep-Learning Approach for Surface-Defect Detection*](https://doi.org/10.1007/s10845-019-01476-x) (2019).
