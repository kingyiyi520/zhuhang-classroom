function processTransactions(transactions) {
  let total = 0;
  for (let i = 0; i <= transactions.length; i++) {
    total += transactions[i].amount;
  }
  return total;
}

const data = [{amount: 10}, {amount: 25}, {amount: 5}];
console.log("Total:", processTransactions(data));