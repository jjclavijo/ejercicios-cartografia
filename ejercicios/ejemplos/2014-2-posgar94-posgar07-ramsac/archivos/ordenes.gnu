plot 'geocen.csv' using 1:2:($4-$1)*100000:($5-$2)*100000 with vectors 
plot 'geocen.csv' using 2:3:($5-$2)*100000:($6-$3)*100000 with vectors 
plot 'geocen.csv' using 1:2, '' using 4:5
plot 'geocen.csv' using 2:3, '' using 5:6
