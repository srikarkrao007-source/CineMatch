document.querySelectorAll('.star-row').forEach(row => {
  const labels = Array.from(
    row.querySelectorAll('.star-label')
  ).reverse();

  labels.forEach((label, i) => {
    label.addEventListener('mouseenter', () => {
      labels.forEach((l, j) => {
        l.querySelector('.star').style.color =
          j <= i ? '#f5b942' : '#3b3b5e';
      });
    });
    label.addEventListener('mouseleave', () => {
      labels.forEach(l => {
        const inp = l.querySelector('input');
        l.querySelector('.star').style.color =
          inp.checked ? '#f5b942' : '#3b3b5e';
      });
    });
  });
});