cd ~/projects/swe3021-toolchain/mcpat_p2
grep -n "data\s*= int(ceil(coredynp.phy_ireg_width\|num_rd_ports    = 2\*coredynp.decodeW\|num_wr_ports    = coredynp.decodeW;\|num_rw_ports    = 1;//the extra\|cache_sz            = data\*XML->sys.core\[ithCore\].archi_Regs_IRF\|coredynp.decodeW\s*=\|decodeW *= *XML" core.cc | head -20
sed -n 1588,1600p core.cc
sed -n 4290,4300p core.cc
md5sum core.cc logic.cc mcpat; git -C . status --short | head
