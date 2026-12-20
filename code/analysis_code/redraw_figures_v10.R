suppressPackageStartupMessages({
  library(ggplot2)
  library(dplyr)
  library(tidyr)
  library(readr)
  library(patchwork)
  library(scales)
  library(ggrepel)
  library(forcats)
  library(splines)
})

root <- Sys.getenv(
  "FIG_ROOT",
  "C:/Users/Public/Documents/codex1220_figwork"
)
outdir <- file.path(root, "figures_v10_r")
source_dir <- file.path(root, "figure_source_data_v10")
dir.create(outdir, showWarnings = FALSE, recursive = TRUE)
dir.create(source_dir, showWarnings = FALSE, recursive = TRUE)

pal <- c(
  dark = "#603341",
  terra = "#AA7462",
  peach = "#DC997B",
  teal = "#679EA1",
  sage = "#C8D4C6",
  taupe = "#CDC1B4",
  mint = "#E1E3DE",
  cream = "#EFE2C6",
  grey = "#A9AAAA"
)
class(pal) <- "unnamed_palette"
`[.unnamed_palette` <- function(x, i) unname(unclass(x)[i])

theme_set(
  theme_classic(base_size = 11, base_family = "Arial") +
    theme(
      text = element_text(colour = "black"),
      axis.text = element_text(colour = "black"),
      axis.title = element_text(colour = "black", face = "bold"),
      plot.title = element_text(colour = "black", face = "bold", size = 13),
      plot.subtitle = element_text(colour = "black"),
      strip.text = element_text(colour = "black", face = "bold"),
      legend.text = element_text(colour = "black"),
      legend.title = element_text(colour = "black", face = "bold"),
      axis.line = element_line(colour = "black", linewidth = 0.35),
      axis.ticks = element_line(colour = "black", linewidth = 0.35),
      panel.border = element_blank(),
      panel.grid.major = element_line(colour = pal["mint"], linewidth = 0.25),
      panel.grid.minor = element_blank(),
      plot.background = element_rect(fill = "white", colour = NA),
      panel.background = element_rect(fill = "white", colour = NA)
    )
)

save_pub <- function(plot, name, width = 11, height = 6.5) {
  ggsave(
    file.path(outdir, name),
    plot = plot,
    width = width,
    height = height,
    dpi = 600,
    device = ragg::agg_png,
    bg = "white"
  )
  ggsave(
    sub("\\.png$", ".pdf", file.path(outdir, name)),
    plot = plot,
    width = width,
    height = height,
    device = cairo_pdf,
    bg = "white"
  )
}

# Data
mimic <- read_csv(file.path(root, "work", "mimic_cohort.csv"), show_col_types = FALSE)
eicu <- read_csv(file.path(root, "work", "eicu_cohort.csv"), show_col_types = FALSE)
mflow <- read_csv(file.path(root, "work", "mimic_cohort_flow.csv"), show_col_types = FALSE)
eflow <- read_csv(file.path(root, "work", "eicu_cohort_flow.csv"), show_col_types = FALSE)

# 1. Funnel/profile chart of cohort construction
flow_labels <- c(
  all_icustays = "All ICU stays",
  first_icu_stay_per_patient = "First stay per patient",
  adult_first_icu = "Adult first ICU stay",
  icu_los_ge_48h = "ICU stay >=48 h",
  invasive_ventilation_ge_48h = "Invasive ventilation >=48 h",
  enteral_or_parenteral_ge_24h = "EN or PN >=24 h",
  available_body_weight = "Available body weight",
  available_weight_and_height = "Weight and height available",
  after_protocol_exclusions = "Final analytic cohort"
)
flow <- bind_rows(
  mflow %>% mutate(cohort = "MIMIC-IV"),
  eflow %>% mutate(cohort = "eICU-CRD")
) %>%
  mutate(
    stage = unname(flow_labels[step]),
    stage = factor(stage, levels = rev(unname(flow_labels)))
  )
p1 <- ggplot(flow, aes(x = stage, y = n, fill = cohort)) +
  geom_col(width = 0.72, colour = "black", linewidth = 0.2) +
  geom_text(aes(label = comma(n)), hjust = -0.12, size = 3.2, colour = "black") +
  coord_flip() +
  facet_wrap(~cohort, scales = "free_x") +
  scale_fill_manual(values = c("MIMIC-IV" = pal["teal"], "eICU-CRD" = pal["peach"])) +
  scale_y_continuous(labels = comma, expand = expansion(mult = c(0, 0.18))) +
  labs(title = "Cohort construction profile", x = NULL, y = "Number of ICU stays", fill = NULL) +
  theme(legend.position = "none")
save_pub(p1, "figure1_cohort_flow.png", 12, 7)
write_csv(flow, file.path(source_dir, "figure1_cohort_flow.csv"))

# 2. Distribution: violin + boxplot + jitter
dist <- bind_rows(
  mimic %>% mutate(cohort = "MIMIC-IV"),
  eicu %>% mutate(cohort = "eICU-CRD")
) %>%
  mutate(nnc_pct = 100 * nnc_share_of_corrected)
p2 <- ggplot(dist, aes(x = cohort, y = nnc_pct, fill = cohort)) +
  geom_violin(trim = FALSE, alpha = 0.75, colour = "black", linewidth = 0.3) +
  geom_boxplot(width = 0.14, outlier.shape = NA, colour = "black", fill = "white") +
  geom_jitter(width = 0.08, alpha = 0.12, size = 0.6, colour = "black") +
  geom_hline(yintercept = 15, linetype = "dashed", colour = pal["dark"], linewidth = 0.5) +
  scale_fill_manual(values = c("MIMIC-IV" = pal["teal"], "eICU-CRD" = pal["peach"])) +
  labs(title = "Non-nutritional calories as a share of corrected energy",
       x = NULL, y = "NNC share (%)", fill = NULL) +
  theme(legend.position = "none")
save_pub(p2, "figure2_nnc_share_distribution.png", 8.5, 6)
write_csv(dist %>% select(cohort, nnc_pct), file.path(source_dir, "figure2_nnc_share_distribution.csv"))

# 3. Stacked contribution bars
comp <- bind_rows(
  mimic %>% mutate(cohort = "MIMIC-IV"),
  eicu %>% mutate(cohort = "eICU-CRD")
) %>%
  group_by(cohort) %>%
  summarise(
    Propofol = mean(prop_kcal) / mean(corrected_kcal) * 100,
    Dextrose = mean(dex_kcal) / mean(corrected_kcal) * 100,
    Citrate = mean(cit_kcal) / mean(corrected_kcal) * 100
  ) %>%
  pivot_longer(-cohort, names_to = "component", values_to = "kcal_per_100")
p3 <- ggplot(comp, aes(x = cohort, y = kcal_per_100, fill = component)) +
  geom_col(width = 0.58, colour = "black", linewidth = 0.25) +
  geom_text(aes(label = sprintf("%.1f", kcal_per_100)),
            position = position_stack(vjust = 0.5), colour = "black", size = 3.3) +
  scale_fill_manual(values = c(Propofol = pal["terra"], Dextrose = pal["teal"], Citrate = pal["cream"])) +
  labs(title = "Component contribution to corrected energy",
       x = NULL, y = "Mean kcal per 100 kcal", fill = "Component") +
  coord_flip()
save_pub(p3, "figure2b_component_contribution.png", 9, 5)
write_csv(comp, file.path(source_dir, "figure2b_component_contribution.csv"))

# 4. Agreement scatter and Bland-Altman
agreement <- bind_rows(
  mimic %>% mutate(cohort = "MIMIC-IV"),
  eicu %>% mutate(cohort = "eICU-CRD")
) %>%
  mutate(mean_ratio = (nominal_supply_ratio + corrected_supply_ratio) / 2,
         diff_ratio = corrected_supply_ratio - nominal_supply_ratio)
p4a <- ggplot(agreement, aes(nominal_supply_ratio, corrected_supply_ratio, colour = cohort)) +
  geom_point(alpha = 0.25, size = 0.9) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", colour = "black", linewidth = 0.4) +
  facet_wrap(~cohort, scales = "free") +
  scale_colour_manual(values = c("MIMIC-IV" = pal["teal"], "eICU-CRD" = pal["terra"])) +
  labs(title = "Nominal versus corrected energy ratio", x = "Nominal ratio", y = "Corrected ratio") +
  theme(legend.position = "none")
p4b <- ggplot(agreement, aes(mean_ratio, diff_ratio, colour = cohort)) +
  geom_point(alpha = 0.25, size = 0.9) +
  geom_hline(yintercept = 0, colour = "black", linewidth = 0.35) +
  facet_wrap(~cohort, scales = "free") +
  scale_colour_manual(values = c("MIMIC-IV" = pal["teal"], "eICU-CRD" = pal["terra"])) +
  labs(title = "Bland-Altman agreement", x = "Mean of nominal and corrected ratio", y = "Corrected minus nominal") +
  theme(legend.position = "none")
p4 <- p4a / p4b
save_pub(p4, "figure11_measurement_error_agreement.png", 11, 8)
write_csv(agreement %>% select(cohort, nominal_supply_ratio, corrected_supply_ratio, mean_ratio, diff_ratio),
          file.path(source_dir, "figure11_measurement_error_agreement.csv"))

# 5. Threshold proximity area chart
proximity <- read_csv(file.path(root, "tables", "table13_reclassification_by_threshold_distance.csv"),
                      show_col_types = FALSE) %>%
  mutate(margin_group = factor(margin_group, levels = c("0–2.5 pp", "2.5–5 pp", "5–10 pp", "10–20 pp", "≥20 pp")))
p5 <- ggplot(proximity, aes(x = margin_group, y = 100 * reclassified_pct,
                            group = cohort, fill = cohort, colour = cohort)) +
  geom_area(alpha = 0.18, position = "identity", outlier.size = 0) +
  geom_line(linewidth = 0.9) +
  geom_point(size = 2.3, shape = 21, stroke = 0.5, fill = "white") +
  facet_wrap(~cohort, scales = "free_y") +
  scale_fill_manual(values = c("MIMIC-IV" = pal["teal"], "eICU-CRD" = pal["peach"])) +
  scale_colour_manual(values = c("MIMIC-IV" = pal["dark"], "eICU-CRD" = pal["terra"])) +
  labs(title = "Reclassification is concentrated near feeding thresholds",
       x = "Distance to nearest threshold", y = "Reclassified (%)") +
  theme(legend.position = "none", axis.text.x = element_text(angle = 25, hjust = 1))
save_pub(p5, "figure8_threshold_proximity.png", 11, 5.5)
write_csv(proximity, file.path(source_dir, "figure8_threshold_proximity.csv"))

# 6. Confusion matrices heatmap
cm_m <- read_csv(file.path(root, "tables", "table3_confusion_matrix_mimic.csv"), show_col_types = FALSE) %>%
  rename(nominal = 1) %>% mutate(cohort = "MIMIC-IV")
cm_e <- read_csv(file.path(root, "tables", "table3_confusion_matrix_eicu.csv"), show_col_types = FALSE) %>%
  rename(nominal = 1) %>% mutate(cohort = "eICU-CRD")
cm <- bind_rows(cm_m, cm_e) %>%
  pivot_longer(cols = c(underfed, adequate, overfed), names_to = "corrected", values_to = "count") %>%
  group_by(cohort) %>%
  mutate(text_colour = ifelse(count > max(count) * 0.55, "white", "black")) %>%
  ungroup()
p6 <- ggplot(cm, aes(nominal, corrected, fill = count)) +
  geom_tile(colour = "white", linewidth = 1.2) +
  geom_text(aes(label = comma(count), colour = text_colour), size = 4.3, fontface = "bold") +
  scale_colour_identity() +
  scale_fill_gradient(low = pal["cream"], high = pal["dark"]) +
  facet_wrap(~cohort) +
  labs(title = "Nominal versus corrected feeding categories",
       x = "Nominal category", y = "Corrected category", fill = "Patients") +
  theme(panel.grid = element_blank(), axis.text.x = element_text(angle = 25, hjust = 1))
save_pub(p6, "figure3_confusion_matrices.png", 11, 5.5)
write_csv(cm, file.path(source_dir, "figure3_confusion_matrices.csv"))

# 7. RCS nominal and corrected curves
curves <- read_csv(file.path(root, "tables", "table4_rcs_curve_points.csv"), show_col_types = FALSE)
p7 <- ggplot(curves, aes(supply_ratio, predicted_probability, colour = model)) +
  geom_line(linewidth = 1.1) +
  facet_wrap(~cohort, scales = "free") +
  scale_colour_manual(values = c(nominal = pal["terra"], corrected = pal["teal"])) +
  labs(title = "Adjusted mortality curves",
       x = "Energy supply ratio", y = "Predicted mortality", colour = NULL)
save_pub(p7, "figure4_rcs_nominal_corrected.png", 11.5, 5.2)
write_csv(curves, file.path(source_dir, "figure4_rcs_nominal_corrected.csv"))

# 8. RCS bootstrap bands (bootstrap computed in R)
prep_mimic <- mimic %>%
  mutate(
    age = as.numeric(age),
    female = as.integer(toupper(gender) %in% c("F", "FEMALE")),
    bmi = ifelse(is.na(bmi), median(bmi, na.rm = TRUE), bmi),
    surgical = as.integer(medical_surgical == "surgical"),
    crrt = as.integer(crrt_procedure)
  )
prep_eicu <- eicu %>%
  mutate(
    age = as.numeric(age_num),
    female = as.integer(tolower(gender) == "female"),
    bmi = as.numeric(bmi),
    apachescore = ifelse(is.na(apachescore), median(apachescore, na.rm = TRUE), apachescore)
  )
band_one <- function(df, exposure, cohort, formula_rhs, nboot = 300) {
  for (nm in names(df)) {
    if (is.character(df[[nm]])) df[[nm]] <- factor(df[[nm]])
  }
  grid <- seq(quantile(df[[exposure]], 0.01, na.rm = TRUE),
              quantile(df[[exposure]], 0.99, na.rm = TRUE), length.out = 160)
  tf <- as.formula(paste("hospital_mortality ~", sprintf("ns(`%s`, df=4)", exposure), "+", formula_rhs))
  fit <- glm(tf, data = df, family = binomial())
  newdf <- df[rep(1, length(grid)), , drop = FALSE]
  newdf[[exposure]] <- grid
  main <- predict(fit, newdata = newdf, type = "response")
  mat <- matrix(NA_real_, nrow = nboot, ncol = length(grid))
  set.seed(20261220)
  for (b in seq_len(nboot)) {
    idx <- sample.int(nrow(df), replace = TRUE)
    fb <- try(glm(tf, data = df[idx, ], family = binomial()), silent = TRUE)
    if (!inherits(fb, "try-error")) {
      mat[b, ] <- predict(fb, newdata = newdf, type = "response")
    }
  }
  data.frame(cohort = cohort, model = sub(".*\\|\\|", "", exposure),
             exposure = exposure, ratio = grid, probability = main,
             lower = apply(mat, 2, quantile, 0.025, na.rm = TRUE),
             upper = apply(mat, 2, quantile, 0.975, na.rm = TRUE))
}
band_data <- bind_rows(
  band_one(prep_mimic, "nominal_supply_ratio", "MIMIC-IV",
           "age + female + bmi + vent_hours + surgical + crrt"),
  band_one(prep_mimic, "corrected_supply_ratio", "MIMIC-IV",
           "age + female + bmi + vent_hours + surgical + crrt"),
  band_one(prep_eicu, "nominal_supply_ratio", "eICU-CRD",
           "age + female + bmi + apachescore"),
  band_one(prep_eicu, "corrected_supply_ratio", "eICU-CRD",
           "age + female + bmi + apachescore")
) %>% mutate(model = ifelse(grepl("corrected", exposure), "Corrected", "Nominal"))
p8 <- ggplot(band_data, aes(ratio, probability, group = model, colour = model, fill = model)) +
  geom_ribbon(aes(ymin = lower, ymax = upper), alpha = 0.16, colour = NA) +
  geom_line(linewidth = 1) +
  facet_wrap(~cohort, scales = "free") +
  scale_colour_manual(values = c(Nominal = pal["terra"], Corrected = pal["teal"])) +
  scale_fill_manual(values = c(Nominal = pal["peach"], Corrected = pal["sage"])) +
  labs(title = "Pointwise bootstrap uncertainty bands",
       x = "Energy supply ratio", y = "Predicted mortality", colour = NULL, fill = NULL)
save_pub(p8, "figure12_rcs_bootstrap_bands.png", 11.5, 5.2)
write_csv(band_data, file.path(source_dir, "figure12_rcs_bootstrap_bands.csv"))

# 9. Hospital bubble chart
hosp <- read_csv(file.path(root, "tables", "eicu_hospital_nnc_share.csv"), show_col_types = FALSE) %>%
  group_by(hospitalid) %>% slice_head(n = 1) %>% ungroup() %>%
  mutate(rank = row_number(nnc_share_median))
p9 <- ggplot(hosp, aes(rank, 100 * nnc_share_median)) +
  geom_point(aes(size = n, fill = mortality), shape = 21, colour = "black", stroke = 0.35, alpha = 0.9) +
  scale_fill_gradient(low = pal["cream"], high = pal["dark"]) +
  scale_size_continuous(range = c(2, 9)) +
  geom_hline(yintercept = 15, linetype = "dashed", colour = pal["terra"], linewidth = 0.45) +
  labs(title = "Between-hospital variation in NNC share",
       x = "Hospitals ordered by median NNC share", y = "Median NNC share (%)",
       size = "Patients", fill = "Mortality") +
  theme(axis.text.x = element_blank(), axis.ticks.x = element_blank())
save_pub(p9, "figure5_eicu_hospital_nnc_share.png", 10, 6)
write_csv(hosp, file.path(source_dir, "figure5_eicu_hospital_nnc_share.csv"))

# 10. Temporal stability area and slope chart
temporal <- read_csv(file.path(root, "tables", "table14_temporal_stability.csv"), show_col_types = FALSE)
p10a <- ggplot(filter(temporal, cohort == "MIMIC-IV"),
               aes(relative_year_index, 100 * nnc_share_median)) +
  geom_area(fill = pal["sage"], alpha = 0.55, colour = NA) +
  geom_line(colour = pal["dark"], linewidth = 0.65) +
  labs(title = "MIMIC-IV NNC share", x = "Deidentified year index", y = "Median (%)")
p10b <- ggplot(filter(temporal, cohort == "MIMIC-IV"),
               aes(relative_year_index, 100 * reclassified_pct)) +
  geom_col(fill = pal["peach"], colour = "black", linewidth = 0.15, width = 0.8) +
  labs(title = "MIMIC-IV reclassification", x = "Deidentified year index", y = "Reclassified (%)")
p10c <- ggplot(filter(temporal, cohort == "eICU-CRD"),
               aes(year, 100 * nnc_share_median)) +
  geom_area(fill = pal["sage"], alpha = 0.55, colour = NA) +
  geom_point(size = 2.5, fill = pal["teal"], shape = 21, colour = "black") +
  geom_line(colour = pal["dark"], linewidth = 0.65) +
  labs(title = "eICU-CRD NNC share", x = "Calendar year", y = "Median (%)")
p10 <- (p10a + p10b) / p10c + plot_layout(heights = c(1, 0.7))
save_pub(p10, "figure9_temporal_stability.png", 12, 7)
write_csv(temporal, file.path(source_dir, "figure9_temporal_stability.csv"))

# 11. Mechanistic outcomes: diverging bars and bubble panel
mech <- read_csv(file.path(root, "tables", "table8_mechanistic_outcomes.csv"), show_col_types = FALSE)
binary <- mech %>% filter(kind == "binary") %>%
  mutate(plot_label = paste0(cohort, ": ", outcome),
         signed = log(odds_ratio),
         direction = ifelse(signed >= 0, "Higher NNC", "Lower NNC"))
continuous <- mech %>% filter(kind == "continuous") %>%
  mutate(plot_label = paste0(cohort, ": ", outcome),
         precision = 1 / pmax(ci_high - ci_low, 0.0001))
p11a <- ggplot(binary, aes(signed, fct_reorder(plot_label, signed), fill = direction)) +
  geom_col(width = 0.65, colour = "black", linewidth = 0.2) +
  geom_vline(xintercept = 0, colour = "black", linewidth = 0.35) +
  scale_fill_manual(values = c("Higher NNC" = pal["teal"], "Lower NNC" = pal["terra"])) +
  labs(title = "Binary mechanistic outcomes", x = "Log odds ratio", y = NULL, fill = NULL)
p11b <- ggplot(continuous, aes(beta, fct_reorder(plot_label, beta))) +
  geom_vline(xintercept = 0, colour = "black", linewidth = 0.35) +
  geom_errorbarh(aes(xmin = ci_low, xmax = ci_high), height = 0.18, colour = pal["dark"]) +
  geom_point(aes(size = precision, fill = cohort), shape = 21, colour = "black", stroke = 0.35) +
  scale_fill_manual(values = c("MIMIC-IV" = pal["teal"], "eICU-CRD" = pal["peach"])) +
  scale_size_continuous(range = c(2, 7), guide = "none") +
  labs(title = "Continuous mechanistic outcomes", x = "Adjusted beta", y = NULL, fill = NULL)
p11 <- p11a / p11b + plot_layout(heights = c(1, 1))
save_pub(p11, "figure7_mechanistic_outcomes.png", 11.5, 8)
write_csv(bind_rows(
  binary %>% transmute(panel = "Binary", outcome, cohort, estimate = signed,
                       ci_low = NA_real_, ci_high = NA_real_),
  continuous %>% transmute(panel = "Continuous", outcome, cohort, estimate = beta,
                           ci_low, ci_high)
), file.path(source_dir, "figure7_mechanistic_outcomes.csv"))

# 12. Sensitivity bubble plot
sens <- read_csv(file.path(root, "tables", "table7_dose_response_sensitivity.csv"), show_col_types = FALSE) %>%
  mutate(direction = case_when(ci_low > 0 ~ "Positive", ci_high < 0 ~ "Negative", TRUE ~ "Uncertain"),
         label = label)
p12 <- ggplot(sens, aes(shift_points, fct_reorder(label, shift_points))) +
  geom_vline(xintercept = 0, colour = "black", linewidth = 0.35) +
  geom_segment(aes(x = ci_low, xend = ci_high, yend = label), colour = pal["taupe"], linewidth = 1.3) +
  geom_point(aes(size = bootstrap_n, fill = direction), shape = 21, colour = "black", stroke = 0.35) +
  scale_fill_manual(values = c(Positive = pal["teal"], Negative = pal["terra"], Uncertain = pal["grey"])) +
  scale_size_continuous(range = c(3, 8)) +
  labs(title = "Sensitivity of the spline minimum",
       x = "Minimum-risk shift (percentage points)", y = NULL,
       fill = "Direction", size = "Bootstrap runs")
save_pub(p12, "figure6_dose_response_sensitivity.png", 11.5, 7)
write_csv(sens, file.path(source_dir, "figure6_dose_response_sensitivity.csv"))

# 13. Regression calibration dumbbell chart
cal <- read_csv(file.path(root, "tables", "table16_regression_calibration.csv"), show_col_types = FALSE) %>%
  select(cohort, nominal_or_per_0.1, corrected_or_per_0.1, regression_calibrated_or_per_0.1) %>%
  pivot_longer(-cohort, names_to = "estimator", values_to = "or") %>%
  mutate(estimator = recode(estimator,
                            nominal_or_per_0.1 = "Nominal",
                            corrected_or_per_0.1 = "Corrected",
                            regression_calibrated_or_per_0.1 = "Regression-calibrated"))
ends <- cal %>% filter(estimator %in% c("Nominal", "Regression-calibrated"))
p13 <- ggplot(cal, aes(or, estimator, colour = cohort)) +
  geom_vline(xintercept = 1, linetype = "dashed", colour = "black", linewidth = 0.35) +
  geom_line(aes(group = cohort), colour = pal["taupe"], linewidth = 1.6) +
  geom_point(size = 3.3, shape = 21, fill = "white", stroke = 0.75) +
  facet_wrap(~cohort, scales = "free") +
  scale_colour_manual(values = c("MIMIC-IV" = pal["dark"], "eICU-CRD" = pal["terra"])) +
  labs(title = "Regression calibration of mortality associations",
       x = "Adjusted odds ratio per 0.10 higher supply ratio", y = NULL) +
  theme(legend.position = "none")
save_pub(p13, "figure10_regression_calibration.png", 11.5, 5.2)
write_csv(cal, file.path(source_dir, "figure10_regression_calibration.csv"))

cat("V10 R figures completed:", length(list.files(outdir, pattern = "\\.png$")), "\n")
