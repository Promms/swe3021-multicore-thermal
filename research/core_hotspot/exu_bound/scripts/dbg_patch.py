"""Insert a stderr print of the EXU geometry and per-access energies into a COPY of mcpat_p2 core.cc
(after core.cc:1300, end of EXECU::EXECU). Print only; no change to any computed value."""
import sys
p = sys.argv[1]
s = open(p).read()
anchor = "\t  area.set_area(area.get_area()+ bypass.area.get_area());\n"
assert s.count(anchor) == 1
dbg = r'''
	  if (ithCore == 0 && coredynp.core_ty != Inorder && coredynp.scheu_ty == PhysicalRegFile) {
	    fprintf(stderr, "EXUDBG vdd %g sckt %g F_sz_um %g int_data_width %d fp_data_width %d phy_ireg_width %d phy_freg_width %d\n",
	      g_tp.peri_global.Vdd, g_tp.sckt_co_eff, interface_ip.F_sz_um, (int)coredynp.int_data_width, (int)coredynp.fp_data_width,
	      (int)coredynp.phy_ireg_width, (int)coredynp.phy_freg_width);
	    fprintf(stderr, "EXUDBG heights_um int_rf %g fp_rf %g alu_fu %g fpu_fu %g mul_fu %g lsq %g iw %g fp_iw %g rob %g\n",
	      rfu->int_regfile_height, rfu->fp_regfile_height, exeu->FU_height, fp_u ? fp_u->FU_height : 0.0, mul ? mul->FU_height : 0.0,
	      lsq_height, scheu->Iw_height, scheu->fp_Iw_height, scheu->ROB_height);
	    fprintf(stderr, "EXUDBG len_um int_data %g int_tag %g mul_data %g mul_tag %g fp_data %g fp_tag %g\n",
	      rfu->int_regfile_height + exeu->FU_height + lsq_height,
	      rfu->int_regfile_height + exeu->FU_height + lsq_height + scheu->Iw_height + scheu->ROB_height,
	      rfu->int_regfile_height + exeu->FU_height + mul->FU_height + lsq_height,
	      rfu->int_regfile_height + exeu->FU_height + mul->FU_height + lsq_height + scheu->Iw_height + scheu->ROB_height,
	      rfu->fp_regfile_height + fp_u->FU_height,
	      rfu->fp_regfile_height + fp_u->FU_height + lsq_height + scheu->fp_Iw_height + scheu->ROB_height);
	    fprintf(stderr, "EXUDBG E_access_J int_data %g (%d b, bit %g) int_tag %g (%d b) mul_data %g mul_tag %g fp_data %g (%d b) fp_tag %g\n",
	      int_bypass->power.readOp.dynamic, int_bypass->data_width, int_bypass->power_bit.readOp.dynamic,
	      intTagBypass->power.readOp.dynamic, intTagBypass->data_width,
	      int_mul_bypass->power.readOp.dynamic, intTag_mul_Bypass->power.readOp.dynamic,
	      fp_bypass->power.readOp.dynamic, fp_bypass->data_width, fpTagBypass->power.readOp.dynamic);
	    fprintf(stderr, "EXUDBG FU alu n %g pa %g base %g | fpu n %g pa %g base %g | mul n %g pa %g base %g\n",
	      exeu->num_fu, exeu->per_access_energy, exeu->base_energy, fp_u->num_fu, fp_u->per_access_energy, fp_u->base_energy,
	      mul->num_fu, mul->per_access_energy, mul->base_energy);
	  }
'''
s = s.replace(anchor, anchor + dbg)
open(p, 'w').write(s)
print('patched')
