# second batch of arXiv API searches (looser), 3 s apart; results to raw/q_1NN.xml
i=100
while IFS= read -r q; do
  i=$((i+1))
  curl -sL -m 40 "https://export.arxiv.org/api/query?search_query=${q}&sortBy=relevance&max_results=25" -o raw/q_$i.xml
  sleep 3
done <<'Q'
abs:incident+AND+abs:detection+AND+abs:%22loop+detectors%22
abs:crash+AND+abs:detection+AND+abs:freeway+AND+abs:detector
abs:%22non-recurrent%22+AND+abs:congestion
abs:%22traffic+anomaly%22+AND+abs:detection+AND+abs:graph
abs:traffic+AND+abs:incident+AND+abs:%22change+point%22
abs:traffic+AND+abs:%22robust+principal+component%22
abs:traffic+AND+abs:%22low-rank%22+AND+abs:anomaly
abs:%22shockwave%22+AND+abs:traffic+AND+abs:detection
abs:%22fundamental+diagram%22+AND+abs:incident
abs:%22capacity+drop%22+AND+abs:freeway
abs:%22false+alarm+rate%22+AND+abs:%22anomaly+detection%22+AND+abs:conformal
abs:%22Bayesian+online+changepoint%22
abs:CUSUM+AND+abs:%22false+alarm%22+AND+abs:%22data-driven%22
abs:%22label+noise%22+AND+abs:%22event+detection%22+AND+abs:temporal
abs:%22top-heavy%22+OR+abs:%22p-norm+push%22+OR+abs:%22accuracy+at+the+top%22
abs:traffic+AND+abs:accident+AND+abs:detection+AND+abs:PeMS
abs:%22incident+impact%22+AND+abs:traffic
abs:%22traffic+incident%22+AND+abs:%22spatiotemporal%22+AND+abs:detection
abs:freeway+AND+abs:incident+AND+abs:%22anomaly+detection%22
abs:%22congestion%22+AND+abs:%22recurrent%22+AND+abs:%22tensor%22+AND+abs:traffic
abs:holiday+AND+abs:traffic+AND+abs:anomaly
abs:%22test-time%22+AND+abs:%22anomaly+detection%22+AND+abs:%22time+series%22+AND+abs:drift
Q
echo done
