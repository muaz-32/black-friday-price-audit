# Addendum to the pre-registration: what kinds of products get misleading "was" prices?

*Draft for registration on OSF as a new registration linked to the original (registered 2026-11-21; `research/preregistration.md`, commit f8e8539), with the **OSF Preregistration** template. Each heading below is one box of that form, in the form's order. Fill in the dates and commit hashes marked [ ] when filing.*

This addendum adds analyses to the registered study. It changes nothing in the registered plan: hypotheses H1 to H3, D1 and D2, their measures, samples and tests stay exactly as registered and are reported first. Everything here is reported after them, under its own heading, as addendum analyses.

---

## Registration details (metadata page)

**Title:** Addendum: what kinds of products get misleading "was" prices on Black Friday? Product categories, stores and price paths in 46,000 online stores

**Description:** An addendum to "Do 'was' prices tell the truth on Black Friday?" (OSF, registered 2026-11-21). Using the same data and measures, we classify products into a standard category tree with a text model that never sees prices, validate the classification by hand, and test whether misleading reference prices vary more between stores than between product categories. We also describe the measures by category, sort reductions into price-path types, match identical products across stores, and build a predictive model, all labelled as descriptive or exploratory. Filed after the Black Friday data were collected and before any analysis by category was run.

**Contributors:** [your name, affiliation]

**Repository:** https://github.com/muaz-32/black-friday-price-audit. Measurement code unchanged since commit `98a0516`. The classifier and the addendum analyses will be in `research/categories.py` and `research/addendum.py`; their commits are recorded when they are frozen (see "Starting and stopping rules").

---

## Overview

### Research questions or hypotheses

Research questions:

- **RQ5.** Do misleading reference prices depend more on the store or on the kind of product?
- **RQ6.** How do the advertised discount, the real discount and the registered measures differ across product categories?
- **RQ7.** What shapes do the price paths of Black Friday reductions take, and which last into the new year?

Confirmatory hypothesis of this addendum:

- **H4.** Among eligible reduced variants in the Black Friday window, **variation in `above_30d_low` between stores is larger than variation between product categories.** Formally, in the model under "Statistical models", the store variance component exceeds the sum of the two category variance components (level 1 and level 2 of the category tree).

  Rationale: if misleading "was" prices are a pricing practice of particular stores, a store's other products should resemble each other more than products of one category resemble each other across stores. If they are driven by the product (for example, categories where manufacturers set recommended prices), the reverse holds. Which one holds matters for enforcement: targeting stores, or targeting categories and suppliers.

Descriptive (no test):

- **D3.** The registered measures by product category (level 1, and level 2 where large enough): share of products reduced, median advertised discount, median real discount, median gap, `above_30d_low`, `never_charged`, `raise_then_cut`, and the D1 share matched or beaten later.
- **D4.** Whether the EU–non-EU difference of H1a holds within each level-1 category.
- **D5.** The share of Black Friday reductions of each price-path type (see "Indices"), by region and category, and how many of each type last until 2027-01-15.

Exploratory (labelled as exploratory in any report): see "Other planned analysis".

### Foreknowledge of data or evidence

**Choice:** **Authors have observed the data, but have not performed the proposed analyses.**

### Explanation of foreknowledge and managing unintended influences

This addendum is filed on [2026-11-__], after the Black Friday window began. What the authors have and have not seen:

- **No category exists yet.** The data hold each store's own free-text product type, tags, title and vendor, but no shared category. The classification described here has not been built or run, so no measure has been computed by category, by price-path type or for matched products.
- **Regional shares.** The automatic per-snapshot summaries (`summary/refprice_runs.csv`) kept running after 2026-11-27 and so show the share of reduced variants above the 30-day low by country group for Black Friday snapshots. The registration said these summaries covered only snapshots before the window; this is recorded in the original's Deviations. The summaries do not apply the registered inclusion rules and show nothing by product.
- **Individual products.** The public dashboard lists up to 150 products per list by title: the largest price cuts, the largest rises, and "was" prices raised without a price cut. The authors have seen some of these lists, and the 200 product pages of the validation sample, all flagged `above_30d_low`. These give an impression of which products are flagged, not measures by category.
- **Collection gaps.** Since 2026-11-26 18:00 UTC, 2,400 to 4,200 WooCommerce stores per snapshot have been refused by their hosts' bot protection (Imunify360). These are gaps under the registered missing-data rules; nothing was changed in response.

Safeguards:

- **The classifier never sees prices.** It reads only product text, and it is built and tuned on products from snapshots before the window (see "Data collection procedures"), then frozen before it is joined with any outcome.
- **The hand-coded test set measures its accuracy before any category result is computed.** The accuracy rules below decide which category levels are used, and they are fixed now.
- **Every choice that could be tuned is fixed here.** That covers the taxonomy, the model, the input text, what is tuned and on which data, the minimum cell sizes, the price-path rules, the seeds and the tests.

---

## Research Design

### Study type

**Choices:** **Non-randomized study** and **Adjustment or control-based design.**

### Intention for causal interpretation

**Choice:** **No intention for causal interpretation.** H4 decomposes variation; it does not identify why stores or categories differ. The predictive model is for prediction only.

### Blinding of experimental treatments

**Choice:** **No blinding is involved.**

### Additional blinding during research or analysis

The classifier is blind to prices and outcomes by construction. The hand coders of the classifier's development and test sets see only the product's title, store product type, tags, vendor and store domain, never its prices or flags.

### Study design

The same observational panel, units and windows as the registered study. This addendum adds one variable per product: its category in a standard tree, assigned from the product's text. All outcomes are the registered measures from `collector/refprice.py`, computed exactly as registered.

### Randomization

No randomization. Random draws, each with a fixed seed:

- the classifier's development set (seed 20261129);
- the classifier's test set (seed 20261128);
- the matched-pair validation set (seed 20261130);
- the predictive model's cross-validation folds and all addendum bootstraps (seed 20261127, as registered).

---

## Sampling

### Data collection procedures

No new collection. The addendum uses the registered snapshots and these fields, which have been collected from the start:

- per product: title, vendor, store product type (Shopify's `product_type`; WooCommerce's first category), tags, and Shopify's creation date;
- per variant: variant title and SKU.

The text comes from the full catalogs in the data releases. Each product takes its text from the first full catalog in the Black Friday window (`catalog-20261127T001722Z`), or from the latest earlier full catalog if it is absent there.

**Taxonomy.** The Google Product Taxonomy (English, `taxonomy-with-ids.en-US.txt`), in its current version at filing (version 2021-09-21, downloaded on 2026-12-09 from `https://www.google.com/basepages/producttype/taxonomy-with-ids.en-US.txt`), stored in the repository as `research/categories/taxonomy-with-ids.en-US.txt` with SHA-256 `30039729880ec5ac4851de088ad228a6898aa253f0de5d5ebea5bb1437478fce`. Levels 1 (21 categories, such as "Apparel & Accessories") and 2 (such as "Clothing") are used in the analyses. Five extra labels are added for items that are not goods:

- gift cards and vouchers;
- shipping protection, insurance and warranties;
- services and bookings;
- deposits, fees and donations;
- samples and swatches.

**Classifier.**

- **Model:** the multilingual sentence-embedding model `intfloat/multilingual-e5-small`, at revision `614241f622f53c4eeff9890bdc4f31cfecc418b3` (the model repository's newest commit on 2026-12-09, dated 2026-04-02), pinned in the code. It runs locally on CPU and is free.
- **Input text:** the product's title, store product type, up to 10 tags and vendor, joined in a fixed template. Tags that look like campaign or system codes (no letters, or a single token with digits and capitals, such as `BF26VIP`) are dropped.
- **Assignment:** each product goes to the taxonomy node, up to level 3, whose path text is most similar to the product text by cosine similarity. That node is then rolled up to its level 1 and level 2.
- **Unclassified:** a product below the similarity threshold is "unclassified".

**What is tuned, and on what.** On the development set only:

- the input template, from three candidates written in advance in the code;
- the similarity threshold, chosen to maximise level-2 accuracy;
- a high-confidence threshold: the lowest at which development-set level-2 accuracy is at least 90%.

After tuning, the code is frozen and its commit recorded. Nothing is tuned afterwards.

**Development set.** 300 products drawn at random from the full catalog of 2026-11-26 00:17 UTC (`catalog-20261126T001721Z`, before the window), from stores listed by the cut-off (2026-11-20) in the H1 regions. Coded by hand at levels 1 and 2.

**Test set.** 400 products from `catalog-20261127T001722Z`, from stores listed by the cut-off in the H1 regions, none of them in the development set:

- 200 drawn from products with at least one variant reduced in that snapshot;
- 200 drawn from products with none.

"Reduced" is the registered definition (compare-at above price by more than `CENT`); no outcome is used in the draw. Coded by hand at levels 1 and 2 after the classifier is frozen, before the classifier's labels are shown. Coders may use free machine translation for product text.

A second coder may code the test set independently; agreement is reported as Cohen's kappa, as for the measurement validation.

### Sample size

The registered Black Friday sample: eligible reduced variants in the window, in included stores in the H1 regions, each entering once at its first reduced snapshot. Each variant takes its product's category. Products classified as non-goods are excluded from the category analyses (their count is reported). Unclassified products are kept as their own category.

For D3's share of products reduced, the denominator is all products listed in `catalog-20261127T001722Z` by included stores. If classifying all of them is estimated to take more than 48 hours of CPU time, a random 10% of those products (seed 20261128) is classified instead, and that is stated.

### Sample size rationale

Fixed by collection. Minimum sizes:

- H4 is tested only if at least 500 stores and at least 10 level-1 categories each contribute at least 50 eligible reduced variants.
- A category is reported on its own in D3 and D4 only if at least **50 stores** contribute an eligible reduced variant to it. Smaller categories are pooled into "other" within their level-1 parent.
- D4 tests a category only if it has at least 50 EU and 50 non-EU stores contributing.

### Starting and stopping rules

1. File this addendum.
2. Code the development set; build and tune the classifier; freeze it and record its commit [ ].
3. Code the test set; compute its accuracy.
4. Classify the products.
5. Run the addendum analyses after the registered analysis, once collection ends on 2027-01-31.

Steps 2 to 4 may happen before 2027-01-31, but no outcome is joined with a category before step 3 is done.

---

## Variables

### Manipulated variables

None.

### Measured variables

- **Category:** level 1 and level 2 of the taxonomy, or "unclassified", or one of the five non-goods labels, from the frozen classifier.
- **Classification confidence:** the cosine similarity, and whether it is above the high-confidence threshold.
- **Campaign tag:** whether any of the product's tags marks a sale campaign. These are tags matching, case-insensitively, `black ?friday`, `cyber ?monday`, `bfcm`, `bf\d{2}`, `cm\d{2}` or the whole word `sale`, from the product's text in `catalog-20261127T001722Z`.
- All registered measures, unchanged.

### Indices

**Price-path type** of each eligible Black Friday reduction. Each is assigned the first type that applies, in this order, using the registered constants:

1. **Permanent sale:** the variant was reduced for at least 50% of the observed time in the prior window.
2. **Raise then cut:** `raise_then_cut` holds.
3. **Inflated reference:** `above_30d_low` holds.
4. **Genuine:** none of the above. The was-price is within `CENT` of the 30-day low or below it.

**Lasting** (for D5): the variant's price on the first snapshot of 2027-01-15 is at or below its Black Friday price (as D1). Measured under D1's rules: store read successfully, not cut off, variant still listed.

---

## Analysis Plan

### Statistical models

**Accuracy rules (decided before any category result).** Accuracy is the share of test-set products where the classifier's label equals the hand code, with Wilson 95% intervals.

- Level 1 is used only if the lower bound of its accuracy interval is at least **0.75**.
- Level 2 is used only if its lower bound is at least **0.60**. Otherwise H4 and D3 use level 1 alone, and the level-2 component is dropped from the H4 model.
- If level 1 fails, H4 is not tested and the category analyses are reported as exploratory, with their accuracy.

**H4.**

- **Model:** a binomial generalized linear mixed model on cells of store × level-2 category. The response is the count of eligible variants above the 30-day low out of all eligible variants in the cell.
  - Fixed effects: region (EU, UK, US, AU, CA) and platform.
  - Random intercepts: store, level-1 category, and level-2 category within level 1.
  - Fitted with `lme4::glmer` in R, by Laplace approximation.
- **Quantity:** the ratio of the store variance to the sum of the two category variances, on the latent logit scale. Shares of latent variance use π²/3 for the residual.
- **Inference:** a 95% percentile interval for the log of the ratio, from 500 bootstrap resamples of stores (seed 20261127). The number of resamples is lower than the registered 2,000 because each refit is slow. **H4 is supported if the lower bound is above 0**, contradicted if the upper bound is below 0, and inconclusive otherwise.
- **Robustness**, reported with estimates, not as separate tests:
  - (a) high-confidence classifications only;
  - (b) excluding the 5% of stores with the most eligible variants;
  - (c) `never_charged` as the outcome;
  - (d) each platform separately;
  - (e) level-1 categories only.

  Misclassification moves products between categories at random with respect to the store, which shrinks the category variances and so favours H4. Check (a) and the test-set accuracy show how much this matters.

**D3.** For each category, store-level medians and shares with store-clustered bootstrap 95% intervals (2,000 resamples, seed 20261127), as for the registered measures.

**D4.** The H1a model with an EU × level-1 category interaction, giving the EU average marginal effect within each category. Its heterogeneity is described by a likelihood-ratio test of the interaction. This is reported descriptively; it is not a confirmatory test.

**D5.** Shares of each price-path type, and of lasting reductions within each type, by region and level-1 category, with store-clustered bootstrap intervals.

### Transformations

As registered. Category enters as random effects (H4) or as indicators (D4).

### Inference criteria

H4 is the single confirmatory test of this addendum, decided by its bootstrap interval as above. It is not part of the Holm correction of H1a and H1b. Everything else here is descriptive or exploratory.

### Data inclusion and exclusion

As registered: the Black Friday window, store inclusion rules, regions, eligibility and outlier rules are unchanged. In addition:

- products labelled as non-goods are excluded from category analyses;
- the classifier's development and test products stay in the analyses (they are a negligible share, and their categories are the classifier's, not the hand codes).

### Missing data

As registered. A product with no text in any full catalog is unclassified.

### Other planned analysis

Exploratory, labelled as exploratory in any report:

- **Cross-store matching.**
  - **Matching:** the same product sold by several stores, matched by vendor (not empty, and not the store's own name) and normalised title (lower case, without sizes, colours and punctuation), in the same currency.
  - **Validation:** 200 matched pairs (seed 20261130) are checked by hand. The analysis goes ahead only if the lower bound of the precision interval is at least 0.85.
  - **Questions:** how often matched stores show the same compare-at price (within 1%), which suggests a supplier's recommended price; and whether `above_30d_low` is more common when they do.
- **Campaign tags.** Whether products a store tagged for a sale campaign differ in the measures from that store's other reduced products (within-store comparison).
- **Unsupervised price paths.** k-means clustering of daily price paths, each normalised by its prior-window time-weighted average, from 30 days before to 45 days after the reduction start. k is chosen from 3 to 8 by silhouette (seed 20261127), and the clusters are compared with the rule-based types.
- **Predictive model.**
  - **Model:** a gradient-boosted classifier (LightGBM) predicting `above_30d_low`.
  - **Features:** only what a shopper or regulator can see without the price history: category, advertised discount, whether it is a round number (within 0.5 points of a multiple of 5%), price in euros, store size, platform, region, product age (Shopify), number of variants, and campaign tag.
  - **Evaluation:** 5-fold cross-validation grouped by store (seed 20261127), with AUC, calibration and SHAP values.
  - **Use:** reported as prediction only. It is never used to name stores.
- **Stock.** The share of Black Friday reductions of each price-path type that became unavailable by 2026-11-30.

---

## Other

### Context and additional information

- **The classification is a measurement and can be wrong.** It is validated before use, and its accuracy is reported with every category result.
- **Store-supplied text is noisy, multilingual, and on WooCommerce limited to the first category.** The input template and the non-goods labels handle the most common problems (such as vendor names entered as product types, campaign tags, and shipping-protection items).
- **Zero cost.** Every tool used is free and runs on a personal computer.
- **Store names.** As in the registered study, results are reported by region, platform and category. Individual stores are not named as misleading.

---

## Deviations (kept in the repository after filing; not part of the form)

None yet.
