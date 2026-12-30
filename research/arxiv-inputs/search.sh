# arXiv API searches, 3 s apart; results to raw/q_N.xml
i=0
while IFS= read -r q; do
  i=$((i+1))
  curl -sL -m 40 "https://export.arxiv.org/api/query?search_query=${q}&sortBy=relevance&max_results=30" -o raw/q_$i.xml
  sleep 3
done <<'Q'
all:%22traffic+incident+detection%22
abs:%22incident+detection%22+AND+abs:%22loop+detector%22
abs:crash+AND+abs:detection+AND+abs:%22loop+detector%22
abs:%22non-recurrent+congestion%22
abs:%22traffic+anomaly+detection%22+AND+abs:sensor
abs:%22incident+duration%22+AND+abs:traffic
abs:%22change+point%22+AND+abs:traffic+AND+abs:incident
abs:%22false+alarm%22+AND+abs:%22anomaly+detection%22+AND+abs:%22time+series%22+AND+abs:control
abs:%22partial+AUC%22+AND+abs:optimization
abs:%22shock+wave%22+AND+abs:traffic+AND+abs:detector
abs:%22capacity+drop%22+AND+abs:detection
abs:%22robust+PCA%22+AND+abs:traffic
abs:%22label+noise%22+AND+abs:%22time+series%22+AND+abs:event
abs:%22online+change+point%22+AND+abs:%22false+alarm%22
abs:%22incident%22+AND+abs:PeMS+AND+abs:detection
abs:%22traffic+incident%22+AND+abs:%22low-rank%22
abs:%22top-k%22+AND+abs:%22ranking+loss%22+AND+abs:imbalanced
abs:%22time+series+anomaly+detection%22+AND+abs:%22point+adjustment%22
abs:%22temporal+label+noise%22
abs:%22distribution+shift%22+AND+abs:%22traffic%22+AND+abs:normalization+AND+abs:forecasting
Q
echo done
