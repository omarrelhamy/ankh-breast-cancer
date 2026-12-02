# Frozen B4 proposal experiments

[Colab notebook](../../../notebooks/proposal_correction.ipynb) · [Drive shards and fitted heads](https://drive.google.com/drive/folders/1mTOxKOJ7FD0D6Qf7WxxjY1O0-0wex74_) · [Python entry points](../../../scripts/proposal_correction)

The original YOLO checkpoint generates training proposals from 192 native mammograms in the frozen training split. The binary and three-class logistic heads use L2-normalized frozen B4 features. Training labels require one lesion at IoU ≥0.50 and no second lesion intersecting the padded crop. Background requires at least 64 native pixels of clearance on one axis from every recorded lesion after padding. Ambiguous proposals are excluded. This is an annotation-relative background label. The selected native training subset emphasizes small lesions.

Development uses the original cached boxes, the original context padding and freshly extracted B4 embeddings. Each of five stratified patient-grouped folds calibrates its case cutoff on the other four folds to match their original malignant true-positive count. The lesion-presence experiment multiplies the original malignant probability by the new lesion-presence score before taking the maximum. The three-class head directly scores malignant proposals. Images with no proposals receive score zero.

The additional YOLO ranking experiment uses at most 300 post-NMS candidates at confidence above 0.0001, selects from scores below 0.01 and fits an eight-feature logistic regression on training mammograms. The highest-ranked extra box receives the original B4 score. A five-fold patient-grouped rescue threshold allows zero additional benign calls on each calibration partition. Use `from low_score import compare; compare()` after running the two scripts. The original development cohort has 348 mammograms and 183 patients.

For interruption recovery, each atomic NPZ shard contains aligned proposal records and embeddings for a batch of up to 24 mammograms. The two NPZ heads and equivalent JSON weights preserve coefficients, intercepts and class order. The low-confidence ranking checkpoint also contains feature means and scales. The saved model heads are experimental.
