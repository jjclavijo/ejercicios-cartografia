#!/usr/bin/perl

use strict;
use Geo::Proj4;

my $proj = Geo::Proj4->new( proj => "qua_aut", a => 6400000, b => 6400000 );
# Por EJ: my ($x, $y) = $proj->forward(38.40342, -122.81856);

while(<>) {

if ($_ =~ /(^.*gml:coordinates\>)(.*)(\<\/gml:coordinates.*$)/) {
	print "$1";
	my $grupo = $2;
	while($grupo =~ /(\-?\d+\.\d+)\,(\-?\d+\.\d+)\ ?/g){
		my ($x, $y) = $proj->forward($2, $1);
		print "$x,$y ";
		}
	print "$3\n";
	}
else {
	print;
	}
}
